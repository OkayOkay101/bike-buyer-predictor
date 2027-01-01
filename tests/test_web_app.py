import io
import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

PROJECT_DIR = Path(__file__).resolve().parent.parent
ORIG_DATA = PROJECT_DIR / "bike_buyers.csv"


@pytest.fixture()
def isolated_client(tmp_path, monkeypatch):
    data_copy = tmp_path / "bike_buyers.csv"
    hist_copy = tmp_path / "prediction_history.csv"
    shutil.copy(ORIG_DATA, data_copy)

    monkeypatch.setenv("BIKE_DATA_PATH", str(data_copy))
    monkeypatch.setenv("BIKE_HISTORY_PATH", str(hist_copy))

    import web_app

    web_app.reset_cache()
    client = TestClient(web_app.app)
    return client, data_copy, hist_copy


def test_index_serves_html(isolated_client):
    client, _, _ = isolated_client
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Bike Buyer" in resp.text


def test_meta_returns_dataset_summary_and_options(isolated_client):
    client, _, _ = isolated_client
    resp = client.get("/api/meta")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["total_rows"] >= 1000
    assert payload["model"]["k"] == 18
    assert payload["model"]["weights"] == "distance"
    assert "likely_yes" in payload["presets"]
    assert "likely_no" in payload["presets"]
    assert "Region" in payload["options"]
    assert "Commute Distance" in payload["options"]


def test_predict_returns_explanation_and_logs_history(isolated_client):
    client, _, hist_copy = isolated_client
    sample = {
        "marital_status": "Single",
        "gender": "Male",
        "income": 60000,
        "children": 0,
        "education": "Bachelors",
        "occupation": "Professional",
        "home_owner": "Yes",
        "cars": 0,
        "commute_distance": "0-1 Miles",
        "region": "Pacific",
        "age": 35,
    }
    resp = client.post("/api/predict", json=sample)
    assert resp.status_code == 200
    data = resp.json()
    assert data["prediction"] in ("Yes", "No")
    assert 0.0 <= data["confidence_pct"] <= 100.0
    assert abs((data["vote_yes_pct"] + data["vote_no_pct"]) - 100.0) < 0.2
    assert len(data["neighbors"]) == 18
    assert "radar" in data
    assert len(data["radar"]["axes"]) == 4

    # Verify history was persisted
    assert hist_copy.exists()
    hist_df = pd.read_csv(hist_copy)
    assert len(hist_df) == 1
    assert hist_df.iloc[0]["Predicted_Result"] == data["prediction"]


def test_dashboard_returns_all_kpis_and_preserves_nan_rows_by_default(isolated_client):
    client, _, _ = isolated_client
    resp = client.get("/api/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["total_rows"] >= 1000
    assert len(data["by_commute"]) == 5
    assert len(data["by_region"]) == 3
    assert len(data["by_age_group"]) == 5
    assert len(data["by_cars"]) >= 4
    assert len(data["income_distribution"]["yes"]) > 0
    assert len(data["income_distribution"]["no"]) > 0

    # Filtered query reduces rows
    filtered = client.get("/api/dashboard?regions=Pacific&genders=Male&age_min=25&age_max=45")
    assert filtered.status_code == 200
    f_data = filtered.json()
    assert 0 < f_data["kpis"]["total_rows"] < data["kpis"]["total_rows"]


def test_history_lifecycle_export_and_clear(isolated_client):
    client, _, _ = isolated_client
    # Empty initially
    r0 = client.get("/api/history")
    assert r0.status_code == 200
    assert r0.json()["kpis"]["total"] == 0

    # Create one prediction
    client.post(
        "/api/predict",
        json={
            "marital_status": "Married",
            "gender": "Female",
            "income": 40000,
            "children": 2,
            "education": "High School",
            "occupation": "Clerical",
            "home_owner": "No",
            "cars": 2,
            "commute_distance": "5-10 Miles",
            "region": "Europe",
            "age": 48,
        },
    )

    r1 = client.get("/api/history")
    assert r1.status_code == 200
    assert r1.json()["kpis"]["total"] == 1
    assert len(r1.json()["records"]) == 1

    # Export CSV
    exp = client.get("/api/history/export")
    assert exp.status_code == 200
    assert "text/csv" in exp.headers["content-type"]
    assert "Predicted_Result" in exp.text

    # Clear history
    clr = client.delete("/api/history")
    assert clr.status_code == 200
    assert client.get("/api/history").json()["kpis"]["total"] == 0


def test_admin_customer_crud_and_upload_validation(isolated_client):
    client, data_copy, _ = isolated_client
    before = len(pd.read_csv(data_copy))

    # Add customer
    add_resp = client.post(
        "/api/admin/customers",
        json={
            "id": 999991,
            "marital_status": "Single",
            "gender": "Male",
            "income": 75000,
            "children": 0,
            "education": "Bachelors",
            "occupation": "Professional",
            "home_owner": "Yes",
            "cars": 0,
            "commute_distance": "0-1 Miles",
            "region": "Pacific",
            "age": 30,
            "purchased_bike": "Yes",
        },
    )
    assert add_resp.status_code == 200
    assert add_resp.json()["total_rows"] == before + 1

    # Search customer
    lst = client.get("/api/admin/customers?q=999991")
    assert lst.status_code == 200
    assert lst.json()["total"] == 1
    assert lst.json()["items"][0]["ID"] == 999991

    # Delete customer
    del_resp = client.delete("/api/admin/customers/999991")
    assert del_resp.status_code == 200
    assert del_resp.json()["total_rows"] == before

    # Upload invalid CSV schema -> 400
    bad_csv = io.BytesIO(b"col_a,col_b\n1,2\n")
    bad_up = client.post(
        "/api/admin/upload",
        files={"file": ("bad.csv", bad_csv, "text/csv")},
    )
    assert bad_up.status_code == 400


def test_admin_cv_and_grid_search(isolated_client):
    client, _, _ = isolated_client
    cv = client.post("/api/admin/cv")
    assert cv.status_code == 200
    cv_data = cv.json()
    assert len(cv_data["fold_scores"]) == 10
    assert 0.5 <= cv_data["mean_accuracy"] <= 1.0

    gs = client.post("/api/admin/grid-search")
    assert gs.status_code == 200
    gs_data = gs.json()
    assert 1 <= gs_data["best_k"] <= 30
    assert len(gs_data["curve"]) == 30


def _wcag_contrast(hex1: str, hex2: str) -> float:
    def _lum(hx: str) -> float:
        h = hx.lstrip("#")
        rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    l1, l2 = _lum(hex1), _lum(hex2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_light_theme_tokens_meet_wcag_aa_contrast(isolated_client):
    import re

    client, _, _ = isolated_client
    css_resp = client.get("/static/styles.css")
    assert css_resp.status_code == 200
    tokens = dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})", css_resp.text))

    required = [
        "--bg-canvas",
        "--bg-surface",
        "--bg-subtle",
        "--border-hairline",
        "--border-strong",
        "--border-control",
        "--ink-primary",
        "--ink-secondary",
        "--ink-muted",
        "--accent",
        "--accent-hover",
        "--accent-soft",
        "--accent-border",
        "--success",
        "--warning",
        "--warning-soft",
        "--danger",
        "--danger-ink",
        "--danger-soft",
        "--danger-border",
    ]
    for tok in required:
        assert tok in tokens, f"Missing CSS token: {tok}"

    assert _wcag_contrast(tokens["--ink-primary"], tokens["--bg-surface"]) >= 7.0
    assert _wcag_contrast(tokens["--ink-primary"], tokens["--bg-canvas"]) >= 7.0
    assert _wcag_contrast(tokens["--ink-secondary"], tokens["--bg-surface"]) >= 4.5
    assert _wcag_contrast(tokens["--ink-muted"], tokens["--bg-surface"]) >= 5.5
    assert _wcag_contrast("#FFFFFF", tokens["--accent"]) >= 4.5
    assert _wcag_contrast(tokens["--accent"], tokens["--bg-surface"]) >= 4.5
    assert _wcag_contrast("#FFFFFF", tokens["--danger"]) >= 4.5
    assert _wcag_contrast(tokens["--danger-ink"], tokens["--danger-soft"]) >= 4.5
    assert _wcag_contrast(tokens["--border-control"], tokens["--bg-surface"]) >= 3.0
    assert _wcag_contrast(tokens["--warning"], tokens["--warning-soft"]) >= 4.5

    js_text = _fetch_all_js(client)
    assert 'COLOR_YES = "#047857"' in js_text


def _fetch_all_js(client) -> str:
    paths = [
        "/static/app.js",
        "/static/js/core.js",
        "/static/js/predict.js",
        "/static/js/dashboard.js",
        "/static/js/history_admin.js",
    ]
    chunks = []
    for path in paths:
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed to load {path}: {resp.status_code}"
        chunks.append(resp.text)
    return "\n".join(chunks)


def test_radar_chart_and_ux_accessibility_guards(isolated_client):
    client, _, _ = isolated_client
    js_text = _fetch_all_js(client)
    html_text = client.get("/").text

    # Radar polar axis must place upright ticks on open diagonal (no 90-deg overlap on spoke or 0 at center)
    assert "angle: 45" in js_text
    assert "tickangle: 0" in js_text
    assert "showline: false" in js_text
    assert "tickvals: [25, 50, 75, 100]" in js_text

    # Modal accessibility & Escape close
    assert 'role="dialog"' in html_text
    assert 'aria-modal="true"' in html_text
    assert 'e.key === "Escape"' in js_text

    # Filter pills aria-pressed & mobile responsive 3-col form
    assert "aria-pressed" in js_text
    assert "grid-cols-1 sm:grid-cols-3" in html_text

    # Plotly hidden-tab resize helper
    assert "Plotly.Plots.resize" in js_text


def test_cv_mean_annotation_placed_above_bars_and_history_csv_clean(isolated_client):
    client, _, _ = isolated_client
    js_text = _fetch_all_js(client)
    assert 'text: `— เส้นประ: ค่าเฉลี่ย ${res.mean_accuracy_pct.toFixed(1)}%`' in js_text
    assert 'y: 1.06' in js_text

    hist_path = PROJECT_DIR / "prediction_history.csv"
    if hist_path.exists():
        df = pd.read_csv(hist_path)
        assert set(df["Predicted_Result"].dropna().unique()).issubset({"Yes", "No"})
        assert df["Predicted_Result"].isna().sum() == 0


def test_predict_what_if_save_history_false_and_neighbor_map(isolated_client):
    client, _, hist_copy = isolated_client
    sample = {
        "marital_status": "Single",
        "gender": "Male",
        "income": 60000,
        "children": 0,
        "education": "Bachelors",
        "occupation": "Professional",
        "home_owner": "Yes",
        "cars": 0,
        "commute_distance": "0-1 Miles",
        "region": "Pacific",
        "age": 35,
        "save_history": False,
    }
    resp = client.post("/api/predict", json=sample)
    assert resp.status_code == 200
    data = resp.json()
    assert data["saved_to_history"] is False
    assert not hist_copy.exists()
    assert "neighbor_map" in data
    nmap = data["neighbor_map"]
    assert len(nmap["explained_variance_pct"]) == 2
    assert isinstance(nmap["query"]["x"], float)
    assert len(nmap["neighbors"]) == 18
    assert len(nmap["background"]) >= 100


def test_dashboard_v31_cross_filters_heatmap_demographics_and_insights(isolated_client):
    client, _, _ = isolated_client
    resp = client.get("/api/dashboard")
    assert resp.status_code == 200
    data = resp.json()
    assert "insights" in data
    assert "heatmap" in data
    assert len(data["heatmap"]["y_labels"]) == 5
    assert len(data["heatmap"]["x_labels"]) >= 4
    assert len(data["by_education"]) >= 3
    assert len(data["by_marital"]) == 2
    assert len(data["by_home_owner"]) == 2

    # Cross-filter by commute + cars
    cf = client.get("/api/dashboard?commutes=0-1+Miles&cars=0")
    assert cf.status_code == 200
    cf_data = cf.json()
    assert 0 < cf_data["kpis"]["total_rows"] < data["kpis"]["total_rows"]

    # Zero-row filter returns cleanly
    zero = client.get("/api/dashboard?regions=NonExistent")
    assert zero.status_code == 200
    assert zero.json()["kpis"]["total_rows"] == 0
    assert zero.json()["heatmap"]["z"] == []


def test_v31_ui_controls_and_plotly_lifecycle_guards(isolated_client):
    client, _, _ = isolated_client
    html_text = client.get("/").text
    js_text = _fetch_all_js(client)

    assert "whatif-toggle" in html_text
    assert "chart-neighbor-weights" in html_text
    assert "chart-neighbor-map" in html_text
    assert "chart-heatmap" in html_text
    assert "chart-demo-switch" in html_text
    assert "dashboard-insights" in html_text
    assert "active-cross-filters" in html_text

    assert "Plotly.react" in js_text
    assert "Plotly.purge" in js_text
    assert "plotly_click" in js_text


def test_api_error_status_next_id_timeline_and_upload_contract(isolated_client):
    client, data_copy, _ = isolated_client

    # Invalid numeric filter must return HTTP 422
    assert client.get("/api/dashboard?age_min=not_a_number").status_code == 422
    assert client.get("/api/dashboard?age_min=nan").status_code == 422
    assert client.get("/api/dashboard?age_max=inf").status_code == 422
    assert client.get("/api/dashboard?cars=%C2%B2").status_code == 200

    # next_id must exceed max existing ID
    df = pd.read_csv(data_copy)
    meta = client.get("/api/meta").json()
    assert meta["next_id"] == int(df["ID"].max()) + 1

    # Save 1 prediction and verify history timeline date slice (YYYY-MM-DD)
    sample = {
        "marital_status": "Single",
        "gender": "Male",
        "income": 60000,
        "children": 0,
        "education": "Bachelors",
        "occupation": "Professional",
        "home_owner": "Yes",
        "cars": 0,
        "commute_distance": "0-1 Miles",
        "region": "Pacific",
        "age": 35,
        "save_history": True,
    }
    pred = client.post("/api/predict", json=sample)
    assert pred.status_code == 200
    hist = client.get("/api/history").json()
    assert len(hist["timeline"]) >= 1
    assert len(hist["timeline"][0]["date"]) == 10

    # Upload CSV must return total_rows
    csv_bytes = data_copy.read_bytes()
    up = client.post(
        "/api/admin/upload",
        files={"file": ("bike_buyers.csv", csv_bytes, "text/csv")},
    )
    assert up.status_code == 200
    assert up.json()["total_rows"] == len(df)
