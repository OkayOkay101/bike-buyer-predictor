import pandas as pd
import plotly.graph_objects as go

from charts.plotly_charts import (
    PALETTE,
    make_confidence_gauge,
    make_vote_breakdown_bar,
    make_radar_comparison,
    make_target_donut,
    make_buy_rate_bar,
    make_income_distribution,
    make_missing_values_bar,
    make_cv_folds_bar,
    make_grid_search_curve,
    make_history_timeline,
)


def test_palette_has_required_keys():
    for k in ("primary", "yes", "no", "bg", "card", "text", "muted"):
        assert k in PALETTE


def test_prediction_charts_return_plotly_figures():
    g = make_confidence_gauge(84.5, "Yes")
    assert isinstance(g, go.Figure) and len(g.data) >= 1

    v = make_vote_breakdown_bar(68.2, 31.8)
    assert isinstance(v, go.Figure) and len(v.data) == 2

    radar_data = {
        "metrics": ["รายได้", "อายุ", "จำนวนบุตร", "จำนวนรถยนต์"],
        "customer": [60.0, 35.0, 0.0, 0.0],
        "buyer_avg": [55.0, 40.0, 25.0, 20.0],
        "non_buyer_avg": [45.0, 50.0, 40.0, 45.0],
    }
    r = make_radar_comparison(radar_data)
    assert isinstance(r, go.Figure) and len(r.data) == 3


def test_eda_and_admin_charts_handle_populated_and_empty():
    d = make_target_donut(480, 522)
    assert isinstance(d, go.Figure) and len(d.data) == 1
    assert isinstance(make_target_donut(0, 0), go.Figure)

    rate_df = pd.DataFrame(
        {"Commute Distance": ["0-1 Miles", "10+ Miles"], "Buy Rate (%)": [55.0, 32.0], "Total": [300, 150], "Yes": [165, 48]}
    )
    b = make_buy_rate_bar(rate_df, "Commute Distance", "อัตราการซื้อตามระยะทาง")
    assert isinstance(b, go.Figure) and len(b.data) == 1
    assert isinstance(make_buy_rate_bar(pd.DataFrame(columns=["Commute Distance", "Buy Rate (%)", "Total", "Yes"]), "Commute Distance", "Empty"), go.Figure)

    inc_df = pd.DataFrame({"Income": [60000, 30000, 80000], "Purchased Bike": ["Yes", "No", "Yes"]})
    assert isinstance(make_income_distribution(inc_df), go.Figure)
    assert isinstance(make_income_distribution(pd.DataFrame(columns=["Income", "Purchased Bike"])), go.Figure)

    miss_df = pd.DataFrame({"Column": ["Income", "Age"], "Missing Count": [6, 8], "Missing (%)": [0.6, 0.8]})
    assert isinstance(make_missing_values_bar(miss_df), go.Figure)
    assert isinstance(make_missing_values_bar(pd.DataFrame(columns=["Column", "Missing Count", "Missing (%)"])), go.Figure)

    fold_df = pd.DataFrame({"Fold": ["Fold 1", "Fold 2"], "Accuracy (%)": [68.5, 70.1]})
    assert isinstance(make_cv_folds_bar(fold_df, 69.3), go.Figure)

    curve_df = pd.DataFrame({
        "K": [1, 2, 1, 2],
        "Weights": ["uniform", "uniform", "distance", "distance"],
        "Accuracy (%)": [62.0, 65.0, 64.0, 69.0],
    })
    gs_fig = make_grid_search_curve(curve_df, best_k=2, best_weights="distance", best_score=69.0)
    assert isinstance(gs_fig, go.Figure) and len(gs_fig.data) >= 3

    hist_df = pd.DataFrame({
        "Timestamp": ["2026-12-27 10:00:00", "2026-12-27 10:05:00"],
        "Predicted_Result": ["Yes", "No"],
    })
    assert isinstance(make_history_timeline(hist_df), go.Figure)
    assert isinstance(make_history_timeline(pd.DataFrame(columns=["Timestamp", "Predicted_Result"])), go.Figure)
