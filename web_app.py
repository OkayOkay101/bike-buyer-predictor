import io
import os
import threading
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.analytics import (
    compute_age_group_buy_rate,
    compute_buy_rate_by,
    compute_buy_rate_heatmap,
    compute_dashboard_insights,
    compute_dataset_kpis,
    compute_history_kpis,
    compute_missing_summary,
    compute_radar_profile,
    filter_dataset,
)
from core.data_service import (
    CATEGORICAL_FEATURES,
    COMMUTE_ORDER,
    DATASET_COLUMNS,
    DEMO_PRESETS,
    FEATURE_COLUMNS,
    add_customer_row,
    append_history,
    clear_history,
    delete_customer_by_id,
    file_signature,
    load_dataset,
    load_history,
    save_dataset,
)
from core.model_service import (
    DEFAULT_K,
    DEFAULT_WEIGHTS,
    build_and_fit_model,
    build_pca_projection,
    predict_with_explanation,
    project_query_point,
    run_grid_search,
    run_stratified_cv,
)

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

app = FastAPI(title="Bike Buyer Predictor — Swiss Editorial Edition", version="3.0.0")

if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

_LOCK = threading.Lock()
_FILE_LOCK = threading.Lock()
_CACHE: dict[str, Any] = {"sig": None, "path": None, "df": None, "model": None, "pca_proj": None}


def _data_path() -> str:
    return os.environ.get("BIKE_DATA_PATH", str(BASE_DIR / "bike_buyers.csv"))


def _history_path() -> str:
    return os.environ.get("BIKE_HISTORY_PATH", str(BASE_DIR / "prediction_history.csv"))


def reset_cache() -> None:
    with _LOCK:
        _CACHE.update({"sig": None, "path": None, "df": None, "model": None, "pca_proj": None})


def _get_state() -> tuple[pd.DataFrame, Any]:
    path = _data_path()
    sig = file_signature(path)
    with _LOCK:
        if _CACHE["path"] == path and _CACHE["sig"] == sig and _CACHE["model"] is not None:
            return _CACHE["df"], _CACHE["model"]
        df = load_dataset(path)
        model = build_and_fit_model(df, n_neighbors=DEFAULT_K, weights=DEFAULT_WEIGHTS)
        pca_proj = build_pca_projection(model, df)
        _CACHE.update({"sig": sig, "path": path, "df": df, "model": model, "pca_proj": pca_proj})
        return df, model


def _get_pca_proj() -> dict[str, Any]:
    _get_state()
    with _LOCK:
        return _CACHE["pca_proj"]


def _safe_round(val: Any, ndigits: int = 1) -> float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    if np.isnan(f) or np.isinf(f):
        return None
    return round(f, ndigits)


def _clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert DataFrame to JSON-safe list of dicts (NaN/NA/NaT -> None)."""
    clean = df.astype(object).where(pd.notna(df), None)
    records = []
    for row in clean.to_dict(orient="records"):
        fixed = {}
        for k, v in row.items():
            if v is None:
                fixed[k] = None
            elif isinstance(v, (np.integer,)):
                fixed[k] = int(v)
            elif isinstance(v, (np.floating, float)):
                fixed[k] = None if (np.isnan(v) or np.isinf(v)) else float(v)
            elif isinstance(v, pd.Timestamp):
                fixed[k] = v.isoformat()
            else:
                fixed[k] = v
        records.append(fixed)
    return records


class PredictRequest(BaseModel):
    marital_status: str = Field(..., min_length=1)
    gender: str = Field(..., min_length=1)
    income: float = Field(..., ge=0)
    children: int = Field(..., ge=0, le=20)
    education: str = Field(..., min_length=1)
    occupation: str = Field(..., min_length=1)
    home_owner: str = Field(..., min_length=1)
    cars: int = Field(..., ge=0, le=20)
    commute_distance: str = Field(..., min_length=1)
    region: str = Field(..., min_length=1)
    age: int = Field(..., ge=1, le=120)
    save_history: bool = True


class CustomerCreateRequest(PredictRequest):
    id: int = Field(..., ge=1)
    purchased_bike: str = Field(..., pattern="^(Yes|No)$")


def _req_to_feature_df(req: PredictRequest) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Marital Status": req.marital_status,
                "Gender": req.gender,
                "Income": req.income,
                "Children": req.children,
                "Education": req.education,
                "Occupation": req.occupation,
                "Home Owner": req.home_owner,
                "Cars": req.cars,
                "Commute Distance": req.commute_distance,
                "Region": req.region,
                "Age": req.age,
            }
        ]
    )


@app.get("/", response_class=HTMLResponse)
def serve_index():
    index_file = WEB_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), media_type="text/html; charset=utf-8")
    return HTMLResponse("<!doctype html><html><head><title>Bike Buyer Predictor</title></head><body><h1>Bike Buyer Predictor</h1></body></html>")


@app.get("/api/meta")
def get_meta():
    df, _ = _get_state()
    kpis = compute_dataset_kpis(df)
    options: dict[str, list[str]] = {}
    for col in CATEGORICAL_FEATURES:
        vals = sorted([str(v) for v in df[col].dropna().unique().tolist()])
        if col == "Commute Distance":
            ordered = [v for v in COMMUTE_ORDER if v in vals]
            extras = [v for v in vals if v not in ordered]
            vals = ordered + extras
        options[col] = vals

    age_series = df["Age"].dropna()
    age_min = int(age_series.min()) if not age_series.empty else 18
    age_max = int(age_series.max()) if not age_series.empty else 90
    next_id = int(df["ID"].max()) + 1 if "ID" in df.columns and not df["ID"].dropna().empty else 10001

    return {
        "total_rows": kpis["total_rows"],
        "buy_rate_pct": round(kpis["buy_rate_pct"], 1),
        "completeness_pct": round(kpis["completeness_pct"], 1),
        "model": {"algorithm": "K-Nearest Neighbors", "k": DEFAULT_K, "weights": DEFAULT_WEIGHTS},
        "age_bounds": {"min": age_min, "max": age_max},
        "next_id": next_id,
        "options": options,
        "presets": DEMO_PRESETS,
    }


@app.post("/api/predict")
def predict(req: PredictRequest):
    df, model = _get_state()
    pca_proj = _get_pca_proj()
    input_df = _req_to_feature_df(req)
    res = predict_with_explanation(model, df, input_df)
    radar = compute_radar_profile(df, input_df)

    if req.save_history:
        with _FILE_LOCK:
            append_history(input_df, res["prediction"], _history_path())

    qx, qy = project_query_point(model, pca_proj["pca"], input_df)
    id_to_coords = pca_proj["id_to_coords"]
    neighbors_records = _clean_records(res["neighbors_df"])
    neighbor_pts = []
    for n in neighbors_records:
        nid = n.get("ID")
        nx, ny = id_to_coords.get(int(nid), (qx, qy)) if nid is not None else (qx, qy)
        neighbor_pts.append(
            {
                "rank": n.get("Rank"),
                "id": nid,
                "x": nx,
                "y": ny,
                "purchased_bike": n.get("Purchased Bike"),
                "distance": n.get("Distance"),
                "weight": n.get("Weight"),
                "income": n.get("Income"),
                "age": n.get("Age"),
                "region": n.get("Region"),
                "commute_distance": n.get("Commute Distance"),
            }
        )

    return {
        "prediction": res["prediction"],
        "confidence_pct": round(float(res["confidence"]), 2),
        "vote_yes_pct": round(float(res["vote_yes_pct"]), 1),
        "vote_no_pct": round(float(res["vote_no_pct"]), 1),
        "vote_yes": round(float(res["vote_yes"]), 4),
        "vote_no": round(float(res["vote_no"]), 4),
        "saved_to_history": req.save_history,
        "neighbors": neighbors_records,
        "neighbor_map": {
            "explained_variance_pct": pca_proj["explained_variance_pct"],
            "query": {"x": qx, "y": qy},
            "neighbors": neighbor_pts,
            "background": pca_proj["points"],
        },
        "radar": {
            "axes": radar["metrics"],
            "customer": radar["customer"],
            "buyer_avg": radar["buyer_avg"],
            "non_buyer_avg": radar["non_buyer_avg"],
            "raw_table": _clean_records(radar["raw_table"]),
        },
    }


@app.get("/api/dashboard")
def get_dashboard(
    regions: str | None = Query(default=None),
    genders: str | None = Query(default=None),
    age_min: float | None = Query(default=None),
    age_max: float | None = Query(default=None),
    commutes: str | None = Query(default=None),
    occupations: str | None = Query(default=None),
    cars: str | None = Query(default=None),
):
    df, _ = _get_state()

    region_list = [r.strip() for r in regions.split(",") if r.strip()] if regions else None
    gender_list = [g.strip() for g in genders.split(",") if g.strip()] if genders else None
    commute_list = [c.strip() for c in commutes.split(",") if c.strip()] if commutes else None
    occupation_list = [o.strip() for o in occupations.split(",") if o.strip()] if occupations else None
    cars_list: list[int] | None = None
    if cars:
        parsed_cars = []
        for token in cars.split(","):
            t = token.strip()
            if t.isdigit():
                parsed_cars.append(int(t))
        if parsed_cars:
            cars_list = parsed_cars

    if age_min is not None or age_max is not None:
        lo = age_min if age_min is not None else float("-inf")
        hi = age_max if age_max is not None else float("inf")
        age_tuple = (lo, hi)
    else:
        age_tuple = None

    filtered = filter_dataset(
        df,
        regions=region_list,
        genders=gender_list,
        age_range=age_tuple,
        commutes=commute_list,
        occupations=occupation_list,
        cars=cars_list,
    )
    kpis = compute_dataset_kpis(filtered)

    by_commute = compute_buy_rate_by(filtered, "Commute Distance", order=COMMUTE_ORDER)
    by_region = compute_buy_rate_by(filtered, "Region")
    by_age_group = compute_age_group_buy_rate(filtered)
    by_occupation = compute_buy_rate_by(filtered, "Occupation")
    by_education = compute_buy_rate_by(filtered, "Education")
    by_marital = compute_buy_rate_by(filtered, "Marital Status")
    by_home_owner = compute_buy_rate_by(filtered, "Home Owner")

    cars_valid = filtered.dropna(subset=["Cars", "Purchased Bike"]).copy()
    if not cars_valid.empty:
        cars_valid["CarsLabel"] = cars_valid["Cars"].astype(int).astype(str) + " คัน"
        car_order = [f"{i} คัน" for i in sorted(cars_valid["Cars"].astype(int).unique())]
        by_cars = compute_buy_rate_by(cars_valid, "CarsLabel", order=car_order)
        car_num_order = sorted(cars_valid["Cars"].astype(int).unique().tolist())
    else:
        by_cars = pd.DataFrame(columns=["CarsLabel", "Total", "Yes", "No", "Buy Rate (%)"])
        car_num_order = None

    heatmap = compute_buy_rate_heatmap(
        filtered,
        row_col="Commute Distance",
        col_col="Cars",
        row_order=COMMUTE_ORDER,
        col_order=car_num_order,
    )
    insights = compute_dashboard_insights(filtered)
    missing = compute_missing_summary(filtered)

    yes_inc = filtered.loc[filtered["Purchased Bike"] == "Yes", "Income"].dropna().astype(float).tolist()
    no_inc = filtered.loc[filtered["Purchased Bike"] == "No", "Income"].dropna().astype(float).tolist()

    return {
        "kpis": {
            "total_rows": kpis["total_rows"],
            "yes_count": kpis["yes_count"],
            "no_count": kpis["no_count"],
            "buy_rate_pct": _safe_round(kpis["buy_rate_pct"], 1) or 0.0,
            "avg_income": _safe_round(kpis["avg_income"], 0) or 0.0,
            "buyer_avg_income": _safe_round(kpis["buyer_avg_income"], 0) or 0.0,
            "non_buyer_avg_income": _safe_round(kpis["non_buyer_avg_income"], 0) or 0.0,
            "avg_age": _safe_round(kpis["avg_age"], 1) or 0.0,
            "completeness_pct": _safe_round(kpis["completeness_pct"], 2) or 0.0,
        },
        "insights": insights,
        "heatmap": heatmap,
        "by_commute": _clean_records(by_commute),
        "by_region": _clean_records(by_region),
        "by_age_group": _clean_records(by_age_group),
        "by_cars": _clean_records(by_cars),
        "by_occupation": _clean_records(by_occupation),
        "by_education": _clean_records(by_education),
        "by_marital": _clean_records(by_marital),
        "by_home_owner": _clean_records(by_home_owner),
        "income_distribution": {"yes": yes_inc, "no": no_inc},
        "missing_summary": _clean_records(missing),
    }


@app.get("/api/history")
def get_history():
    with _FILE_LOCK:
        hist = load_history(_history_path())
    kpis = compute_history_kpis(hist)

    timeline = []
    if not hist.empty and "Timestamp" in hist.columns and "Predicted_Result" in hist.columns:
        tmp = hist.copy()
        tmp["Date"] = tmp["Timestamp"].astype(str).str.slice(0, 10)
        grp = tmp.groupby(["Date", "Predicted_Result"]).size().unstack(fill_value=0).reset_index()
        for _, row in grp.iterrows():
            timeline.append(
                {
                    "date": str(row["Date"]),
                    "yes": int(row.get("Yes", 0)),
                    "no": int(row.get("No", 0)),
                }
            )

    return {
        "kpis": {
            "total": kpis["total"],
            "yes_count": kpis["yes_count"],
            "no_count": kpis["no_count"],
            "yes_pct": round(kpis["yes_pct"], 1),
            "no_pct": round(kpis["no_pct"], 1),
            "avg_income": round(kpis["avg_income"], 0),
        },
        "timeline": timeline,
        "records": _clean_records(hist),
    }


@app.get("/api/history/export")
def export_history():
    with _FILE_LOCK:
        hist = load_history(_history_path())
    csv_text = hist.to_csv(index=False)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="prediction_history.csv"'},
    )


@app.delete("/api/history")
def remove_history():
    with _FILE_LOCK:
        clear_history(_history_path())
    return {"status": "cleared"}


@app.get("/api/admin/customers")
def list_customers(
    q: str = Query(default=""),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    df, _ = _get_state()
    view = df.copy()
    if q.strip():
        needle = q.strip().lower()
        mask = view.astype(str).apply(lambda col: col.str.lower().str.contains(needle, regex=False)).any(axis=1)
        view = view[mask]
    total = len(view)
    page = view.iloc[offset : offset + limit]
    return {"total": total, "offset": offset, "limit": limit, "items": _clean_records(page)}


@app.post("/api/admin/customers")
def create_customer(req: CustomerCreateRequest):
    with _FILE_LOCK:
        df, _ = _get_state()
        if "ID" in df.columns and int(req.id) in set(df["ID"].dropna().astype(int).tolist()):
            raise HTTPException(status_code=400, detail=f"รหัสลูกค้า ID {req.id} มีอยู่ในระบบแล้ว")

        row_dict = {
            "ID": req.id,
            "Marital Status": req.marital_status,
            "Gender": req.gender,
            "Income": req.income,
            "Children": req.children,
            "Education": req.education,
            "Occupation": req.occupation,
            "Home Owner": req.home_owner,
            "Cars": req.cars,
            "Commute Distance": req.commute_distance,
            "Region": req.region,
            "Age": req.age,
            "Purchased Bike": req.purchased_bike,
        }
        updated = add_customer_row(df, row_dict, _data_path())
        reset_cache()
        _get_state()
    return {"status": "created", "id": req.id, "total_rows": len(updated)}


@app.delete("/api/admin/customers/{customer_id}")
def remove_customer(customer_id: int):
    with _FILE_LOCK:
        df, _ = _get_state()
        if customer_id not in set(df["ID"].dropna().astype(int).tolist()):
            raise HTTPException(status_code=404, detail=f"ไม่พบรหัสลูกค้า ID {customer_id}")
        updated = delete_customer_by_id(df, customer_id, _data_path())
        reset_cache()
        _get_state()
    return {"status": "deleted", "id": customer_id, "total_rows": len(updated)}


@app.post("/api/admin/upload")
async def upload_dataset(file: UploadFile = File(...)):
    raw = await file.read()
    try:
        new_df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"ไม่สามารถอ่านไฟล์ CSV ได้: {exc}") from exc

    missing_cols = [c for c in DATASET_COLUMNS if c not in new_df.columns]
    if missing_cols:
        raise HTTPException(
            status_code=400,
            detail=f"คอลัมน์ไม่ครบตามมาตรฐาน 13 คอลัมน์ ขาด: {', '.join(missing_cols)}",
        )
    if new_df.empty:
        raise HTTPException(status_code=400, detail="ไฟล์ CSV ไม่มีข้อมูล")

    with _FILE_LOCK:
        save_dataset(new_df[DATASET_COLUMNS], _data_path())
        reset_cache()
        _get_state()
    return {"status": "uploaded", "total_rows": len(new_df)}


@app.post("/api/admin/cv")
def evaluate_cv():
    df, model = _get_state()
    res = run_stratified_cv(model, df, n_splits=10)
    folds = [
        {"fold": str(row["Fold"]), "accuracy_pct": float(row["Accuracy (%)"])}
        for _, row in res["fold_df"].iterrows()
    ]
    return {
        "n_splits": res["n_splits"],
        "mean_accuracy": round(res["mean_accuracy"] / 100.0, 4),
        "mean_accuracy_pct": round(res["mean_accuracy"], 2),
        "std_accuracy_pct": round(res["std_accuracy"], 2),
        "min_accuracy_pct": round(res["min_accuracy"], 2),
        "max_accuracy_pct": round(res["max_accuracy"], 2),
        "fold_scores": folds,
    }


@app.post("/api/admin/grid-search")
def evaluate_grid_search():
    df, model = _get_state()
    res = run_grid_search(model, df, k_range=range(1, 31), cv=10)
    curve_df = res["curve_df"]
    pivoted = curve_df.pivot(index="K", columns="Weights", values="Accuracy (%)").reset_index()
    curve = []
    for _, row in pivoted.iterrows():
        curve.append(
            {
                "k": int(row["K"]),
                "distance_pct": float(row.get("distance", 0.0)),
                "uniform_pct": float(row.get("uniform", 0.0)),
            }
        )
    return {
        "best_k": res["best_k"],
        "best_weights": res["best_weights"],
        "best_score_pct": round(res["best_score"], 2),
        "current_k": DEFAULT_K,
        "curve": curve,
    }


if __name__ == "__main__":
    uvicorn.run("web_app:app", host="127.0.0.1", port=8000, reload=False)
