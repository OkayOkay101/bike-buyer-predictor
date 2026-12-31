import numpy as np
import pandas as pd


def filter_dataset(
    df: pd.DataFrame,
    regions: list[str] | None = None,
    genders: list[str] | None = None,
    age_range: tuple[float, float] | None = None,
    commutes: list[str] | None = None,
    occupations: list[str] | None = None,
    cars: list[int] | None = None,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()
    mask = pd.Series(True, index=df.index)
    if regions is not None:
        mask &= df["Region"].isin(regions)
    if genders is not None:
        mask &= df["Gender"].isin(genders)
    if age_range is not None:
        lo, hi = age_range
        mask &= df["Age"].between(lo, hi, inclusive="both")
    if commutes is not None:
        mask &= df["Commute Distance"].isin(commutes)
    if occupations is not None:
        mask &= df["Occupation"].isin(occupations)
    if cars is not None:
        car_set = {int(c) for c in cars}
        cars_num = pd.to_numeric(df["Cars"], errors="coerce")
        mask &= cars_num.isin(car_set)
    return df[mask].copy()


def compute_dataset_kpis(df: pd.DataFrame) -> dict:
    total = len(df)
    if total == 0:
        return {
            "total_rows": 0,
            "yes_count": 0,
            "no_count": 0,
            "buy_rate_pct": 0.0,
            "avg_income": 0.0,
            "buyer_avg_income": 0.0,
            "non_buyer_avg_income": 0.0,
            "avg_age": 0.0,
            "completeness_pct": 100.0,
        }
    yes_df = df[df["Purchased Bike"] == "Yes"]
    no_df = df[df["Purchased Bike"] == "No"]
    yes_count = len(yes_df)
    no_count = len(no_df)
    total_cells = df.shape[0] * df.shape[1]
    missing_cells = int(df.isna().sum().sum())
    completeness = ((total_cells - missing_cells) / total_cells * 100.0) if total_cells else 100.0

    def _safe_mean(series: pd.Series) -> float:
        val = series.dropna().mean()
        return 0.0 if pd.isna(val) else float(val)

    return {
        "total_rows": total,
        "yes_count": yes_count,
        "no_count": no_count,
        "buy_rate_pct": (yes_count / total) * 100.0,
        "avg_income": _safe_mean(df["Income"]),
        "buyer_avg_income": _safe_mean(yes_df["Income"]),
        "non_buyer_avg_income": _safe_mean(no_df["Income"]),
        "avg_age": _safe_mean(df["Age"]),
        "completeness_pct": completeness,
    }


def compute_buy_rate_by(
    df: pd.DataFrame,
    col: str,
    order: list[str] | None = None,
) -> pd.DataFrame:
    if df.empty or col not in df.columns:
        return pd.DataFrame(columns=[col, "Total", "Yes", "No", "Buy Rate (%)"])
    valid = df.dropna(subset=[col, "Purchased Bike"]).copy()
    if valid.empty:
        return pd.DataFrame(columns=[col, "Total", "Yes", "No", "Buy Rate (%)"])

    grouped = (
        valid.groupby(col, observed=False)["Purchased Bike"]
        .agg(
            Total="count",
            Yes=lambda s: int((s == "Yes").sum()),
            No=lambda s: int((s == "No").sum()),
        )
        .reset_index()
    )
    grouped["Buy Rate (%)"] = np.round((grouped["Yes"] / grouped["Total"]) * 100.0, 1)

    if order:
        cat_order = [v for v in order if v in set(grouped[col])]
        extras = [v for v in grouped[col] if v not in cat_order]
        grouped[col] = pd.Categorical(grouped[col], categories=cat_order + extras, ordered=True)
        grouped = grouped.sort_values(col).reset_index(drop=True)
        grouped[col] = grouped[col].astype(str)
    else:
        grouped = grouped.sort_values("Buy Rate (%)", ascending=False).reset_index(drop=True)
    return grouped


def compute_age_group_buy_rate(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "Age" not in df.columns:
        return pd.DataFrame(columns=["Age Group", "Total", "Yes", "No", "Buy Rate (%)"])
    valid = df.dropna(subset=["Age", "Purchased Bike"]).copy()
    if valid.empty:
        return pd.DataFrame(columns=["Age Group", "Total", "Yes", "No", "Buy Rate (%)"])
    bins = [0, 29, 39, 49, 59, 120]
    labels = ["< 30 ปี", "30–39 ปี", "40–49 ปี", "50–59 ปี", "60+ ปี"]
    valid["Age Group"] = pd.cut(valid["Age"], bins=bins, labels=labels, right=True)
    return compute_buy_rate_by(valid, "Age Group", order=labels)


def compute_missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Column", "Missing Count", "Missing (%)"])
    counts = df.isna().sum()
    counts = counts[counts > 0]
    if counts.empty:
        return pd.DataFrame(columns=["Column", "Missing Count", "Missing (%)"])
    out = pd.DataFrame(
        {
            "Column": counts.index.tolist(),
            "Missing Count": counts.values.astype(int),
            "Missing (%)": np.round(counts.values / len(df) * 100.0, 2),
        }
    ).sort_values("Missing Count", ascending=False).reset_index(drop=True)
    return out


def compute_radar_profile(df: pd.DataFrame, input_df: pd.DataFrame) -> dict:
    """Normalize numeric customer features [0, 100] against Buyer and Non-Buyer averages."""
    metrics = [
        ("Income", "รายได้"),
        ("Age", "อายุ"),
        ("Children", "จำนวนบุตร"),
        ("Cars", "จำนวนรถยนต์"),
    ]
    yes_df = df[df["Purchased Bike"] == "Yes"]
    no_df = df[df["Purchased Bike"] == "No"]

    labels, cust_vals, buyer_vals, non_buyer_vals = [], [], [], []
    raw_rows = []
    for col, label in metrics:
        series = df[col].dropna()
        lo = float(series.min()) if not series.empty else 0.0
        hi = float(series.max()) if not series.empty else 1.0
        span = hi - lo if hi > lo else 1.0

        c_raw = float(input_df[col].iloc[0])
        b_raw = float(yes_df[col].dropna().mean()) if not yes_df[col].dropna().empty else lo
        n_raw = float(no_df[col].dropna().mean()) if not no_df[col].dropna().empty else lo

        def _norm(v: float) -> float:
            return float(np.clip((v - lo) / span * 100.0, 0.0, 100.0))

        labels.append(label)
        cust_vals.append(round(_norm(c_raw), 1))
        buyer_vals.append(round(_norm(b_raw), 1))
        non_buyer_vals.append(round(_norm(n_raw), 1))
        raw_rows.append(
            {
                "Metric": label,
                "Customer": round(c_raw, 1),
                "Buyer Avg": round(b_raw, 1),
                "Non-Buyer Avg": round(n_raw, 1),
            }
        )

    return {
        "metrics": labels,
        "customer": cust_vals,
        "buyer_avg": buyer_vals,
        "non_buyer_avg": non_buyer_vals,
        "raw_table": pd.DataFrame(raw_rows),
    }


def compute_history_kpis(history_df: pd.DataFrame) -> dict:
    total = len(history_df)
    if total == 0:
        return {
            "total": 0,
            "yes_count": 0,
            "no_count": 0,
            "yes_pct": 0.0,
            "no_pct": 0.0,
            "avg_income": 0.0,
        }
    yes_count = int((history_df["Predicted_Result"] == "Yes").sum())
    no_count = int((history_df["Predicted_Result"] == "No").sum())
    valid_total = yes_count + no_count
    avg_inc = history_df["Income"].dropna().mean() if "Income" in history_df.columns else 0.0
    return {
        "total": total,
        "yes_count": yes_count,
        "no_count": no_count,
        "yes_pct": (yes_count / valid_total) * 100.0 if valid_total > 0 else 0.0,
        "no_pct": (no_count / valid_total) * 100.0 if valid_total > 0 else 0.0,
        "avg_income": 0.0 if pd.isna(avg_inc) else float(avg_inc),
    }


def compute_buy_rate_heatmap(
    df: pd.DataFrame,
    row_col: str = "Commute Distance",
    col_col: str = "Cars",
    row_order: list | None = None,
    col_order: list | None = None,
) -> dict:
    """Compute a 2D Buy-Rate (%) matrix with cell counts for interactive heatmaps."""
    if df.empty or row_col not in df.columns or col_col not in df.columns:
        return {"x_labels": [], "y_labels": [], "z": [], "totals": [], "yes_counts": []}

    valid = df.dropna(subset=[row_col, col_col, "Purchased Bike"]).copy()
    if valid.empty:
        return {"x_labels": [], "y_labels": [], "z": [], "totals": [], "yes_counts": []}

    if col_col == "Cars":
        valid["_col_key"] = pd.to_numeric(valid[col_col], errors="coerce")
        valid = valid.dropna(subset=["_col_key"]).copy()
        valid["_col_key"] = valid["_col_key"].astype(int)
        unique_cols = sorted(valid["_col_key"].unique().tolist())
        ordered_cols = [int(c) for c in col_order if int(c) in unique_cols] if col_order else unique_cols
        if col_order:
            ordered_cols += [c for c in unique_cols if c not in ordered_cols]
        x_labels = [f"{c} คัน" for c in ordered_cols]
    else:
        valid["_col_key"] = valid[col_col].astype(str)
        unique_cols = sorted(valid["_col_key"].unique().tolist())
        ordered_cols = [str(c) for c in col_order if str(c) in unique_cols] if col_order else unique_cols
        if col_order:
            ordered_cols += [c for c in unique_cols if c not in ordered_cols]
        x_labels = list(ordered_cols)

    valid["_row_key"] = valid[row_col].astype(str)
    unique_rows = sorted(valid["_row_key"].unique().tolist())
    ordered_rows = [str(r) for r in row_order if str(r) in unique_rows] if row_order else unique_rows
    if row_order:
        ordered_rows += [r for r in unique_rows if r not in ordered_rows]

    grouped = (
        valid.groupby(["_row_key", "_col_key"], observed=False)["Purchased Bike"]
        .agg(
            Total="count",
            Yes=lambda s: int((s == "Yes").sum()),
        )
        .reset_index()
    )
    lookup = {
        (row["_row_key"], row["_col_key"]): (int(row["Yes"]), int(row["Total"]))
        for _, row in grouped.iterrows()
    }

    z, totals, yes_counts = [], [], []
    for r in ordered_rows:
        z_row, t_row, y_row = [], [], []
        for c in ordered_cols:
            y_cnt, t_cnt = lookup.get((r, c), (0, 0))
            t_row.append(t_cnt)
            y_row.append(y_cnt)
            z_row.append(round((y_cnt / t_cnt) * 100.0, 1) if t_cnt > 0 else None)
        z.append(z_row)
        totals.append(t_row)
        yes_counts.append(y_row)

    return {
        "x_labels": x_labels,
        "y_labels": ordered_rows,
        "z": z,
        "totals": totals,
        "yes_counts": yes_counts,
    }


def compute_dashboard_insights(df: pd.DataFrame) -> dict:
    """Generate real, filter-aware insight highlights directly from filtered DataFrame."""
    total = len(df)
    if total == 0:
        return {"total_rows": 0, "low_sample_warning": False, "highlights": []}

    kpis = compute_dataset_kpis(df)
    highlights: list[dict] = []

    by_commute = compute_buy_rate_by(df, "Commute Distance")
    if not by_commute.empty:
        top_c = by_commute.iloc[0]
        highlights.append(
            {
                "label": "ระยะทางซื้อสูงสุด",
                "value": f"{top_c['Commute Distance']} ({top_c['Buy Rate (%)']:.1f}%)",
                "detail": f"ซื้อ {int(top_c['Yes'])}/{int(top_c['Total'])} ราย",
            }
        )

    by_region = compute_buy_rate_by(df, "Region")
    if not by_region.empty:
        top_r = by_region.iloc[0]
        highlights.append(
            {
                "label": "ภูมิภาคเด่นสุด",
                "value": f"{top_r['Region']} ({top_r['Buy Rate (%)']:.1f}%)",
                "detail": f"ซื้อ {int(top_r['Yes'])}/{int(top_r['Total'])} ราย",
            }
        )

    if kpis["yes_count"] > 0 and kpis["no_count"] > 0:
        diff = kpis["buyer_avg_income"] - kpis["non_buyer_avg_income"]
        sign = "+" if diff >= 0 else "-"
        highlights.append(
            {
                "label": "ส่วนต่างรายได้เฉลี่ย",
                "value": f"{sign}${abs(diff):,.0f}",
                "detail": "กลุ่มซื้อเทียบกลุ่มไม่ซื้อ",
            }
        )

    cars_valid = df.dropna(subset=["Cars", "Purchased Bike"]).copy()
    if not cars_valid.empty:
        cars_valid["CarsLabel"] = cars_valid["Cars"].astype(int).astype(str) + " คัน"
        by_cars = compute_buy_rate_by(cars_valid, "CarsLabel")
        if not by_cars.empty:
            top_car = by_cars.iloc[0]
            highlights.append(
                {
                    "label": "จำนวนรถที่ซื้อสูงสุด",
                    "value": f"{top_car['CarsLabel']} ({top_car['Buy Rate (%)']:.1f}%)",
                    "detail": f"ซื้อ {int(top_car['Yes'])}/{int(top_car['Total'])} ราย",
                }
            )

    return {
        "total_rows": total,
        "low_sample_warning": total < 30,
        "highlights": highlights,
    }
