import os
import pandas as pd
import pytest

from core.data_service import DEMO_PRESETS, load_dataset
from core.model_service import (
    build_and_fit_model,
    predict_with_explanation,
    run_stratified_cv,
    run_grid_search,
    build_pca_projection,
    project_query_point,
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_CSV = os.path.join(BASE_DIR, "bike_buyers.csv")


@pytest.fixture(scope="module")
def real_df():
    return load_dataset(REAL_CSV)


@pytest.fixture(scope="module")
def fitted_model(real_df):
    return build_and_fit_model(real_df)


def test_predict_with_explanation_returns_k18_and_votes(fitted_model, real_df):
    inp = pd.DataFrame([DEMO_PRESETS["likely_yes"]])
    res = predict_with_explanation(fitted_model, real_df, inp)

    assert res["prediction"] in ("Yes", "No")
    assert 0.0 <= res["confidence"] <= 100.0
    assert len(res["neighbors_df"]) == 18
    assert {"Distance", "Weight", "Purchased Bike"}.issubset(res["neighbors_df"].columns)
    assert pytest.approx(res["vote_yes_pct"] + res["vote_no_pct"], abs=1e-6) == 100.0
    assert res["vote_yes"] >= 0.0 and res["vote_no"] >= 0.0
    if res["prediction"] == "Yes":
        assert res["vote_yes_pct"] > res["vote_no_pct"]
    else:
        assert res["vote_no_pct"] > res["vote_yes_pct"]


def test_explain_prediction_handles_zero_distance_exact_match(fitted_model, real_df):
    # Pick an exact existing row (without NaNs) so distance == 0.0 occurs
    clean_row = real_df.dropna().iloc[[0]]
    inp = clean_row.drop(columns=["ID", "Purchased Bike"])
    res = predict_with_explanation(fitted_model, real_df, inp)

    assert res["neighbors_df"]["Distance"].min() == pytest.approx(0.0, abs=1e-9)
    assert res["vote_yes_pct"] + res["vote_no_pct"] == pytest.approx(100.0, abs=1e-6)
    assert not pd.isna(res["vote_yes_pct"])
    assert not pd.isna(res["vote_no_pct"])
    assert res["prediction"] == clean_row["Purchased Bike"].iloc[0]


def test_run_stratified_cv_returns_expected_structure(fitted_model, real_df):
    cv = run_stratified_cv(fitted_model, real_df, n_splits=5)
    assert cv["n_splits"] == 5
    assert len(cv["fold_df"]) == 5
    assert 0.0 <= cv["mean_accuracy"] <= 100.0
    assert 0.0 <= cv["std_accuracy"] <= 100.0
    assert cv["min_accuracy"] <= cv["mean_accuracy"] <= cv["max_accuracy"]


def test_run_grid_search_returns_curve_df(fitted_model, real_df):
    # Small k_range for fast unit test
    gs = run_grid_search(fitted_model, real_df, k_range=range(1, 6), cv=3)
    assert gs["best_k"] in range(1, 6)
    assert gs["best_weights"] in ("uniform", "distance")
    assert 0.0 <= gs["best_score"] <= 100.0
    assert len(gs["curve_df"]) == 10  # 5 K values * 2 weight modes
    assert {"K", "Weights", "Accuracy (%)"}.issubset(gs["curve_df"].columns)


def test_build_pca_projection_and_query_point(fitted_model, real_df):
    proj = build_pca_projection(fitted_model, real_df)
    assert len(proj["points"]) == len(real_df)
    assert len(proj["explained_variance_pct"]) == 2
    assert all(0.0 < v < 100.0 for v in proj["explained_variance_pct"])
    sample_pt = proj["points"][0]
    assert {"id", "x", "y", "purchased_bike"}.issubset(sample_pt.keys())

    inp = pd.DataFrame([DEMO_PRESETS["likely_yes"]])
    qx, qy = project_query_point(fitted_model, proj["pca"], inp)
    assert isinstance(qx, float) and isinstance(qy, float)
