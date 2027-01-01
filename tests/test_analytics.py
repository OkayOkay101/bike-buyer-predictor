import pandas as pd
import pytest

from core.data_service import DEMO_PRESETS
from core.analytics import (
    filter_dataset,
    compute_dataset_kpis,
    compute_buy_rate_by,
    compute_age_group_buy_rate,
    compute_missing_summary,
    compute_radar_profile,
    compute_history_kpis,
    compute_buy_rate_heatmap,
    compute_dashboard_insights,
)


def _sample_df():
    return pd.DataFrame([
        {"ID": 1, "Marital Status": "Single", "Gender": "Male", "Income": 60000.0, "Children": 0.0,
         "Education": "Bachelors", "Occupation": "Professional", "Home Owner": "Yes", "Cars": 0.0,
         "Commute Distance": "0-1 Miles", "Region": "Pacific", "Age": 28.0, "Purchased Bike": "Yes"},
        {"ID": 2, "Marital Status": "Married", "Gender": "Female", "Income": 40000.0, "Children": 2.0,
         "Education": "Bachelors", "Occupation": "Clerical", "Home Owner": "Yes", "Cars": 1.0,
         "Commute Distance": "2-5 Miles", "Region": "Europe", "Age": 42.0, "Purchased Bike": "Yes"},
        {"ID": 3, "Marital Status": "Married", "Gender": "Male", "Income": 20000.0, "Children": 4.0,
         "Education": "High School", "Occupation": "Manual", "Home Owner": "No", "Cars": 3.0,
         "Commute Distance": "10+ Miles", "Region": "North America", "Age": 60.0, "Purchased Bike": "No"},
        {"ID": 4, "Marital Status": "Single", "Gender": None, "Income": None, "Children": 1.0,
         "Education": "Partial College", "Occupation": "Management", "Home Owner": "No", "Cars": 2.0,
         "Commute Distance": "5-10 Miles", "Region": "North America", "Age": 50.0, "Purchased Bike": "No"},
    ])


def test_filter_dataset_and_kpis():
    df = _sample_df()
    filtered = filter_dataset(df, regions=["Pacific", "Europe"], genders=["Male", "Female"], age_range=(20, 50))
    assert len(filtered) == 2

    kpis = compute_dataset_kpis(filtered)
    assert kpis["total_rows"] == 2
    assert kpis["yes_count"] == 2
    assert kpis["no_count"] == 0
    assert kpis["buy_rate_pct"] == pytest.approx(100.0)
    assert kpis["avg_income"] == pytest.approx(50000.0)


def test_analytics_handles_empty_filtered_dataframe():
    df = _sample_df()
    empty = filter_dataset(df, regions=["NonExistent"], genders=[], age_range=(90, 100))
    assert empty.empty

    kpis = compute_dataset_kpis(empty)
    assert kpis["total_rows"] == 0
    assert kpis["buy_rate_pct"] == 0.0
    assert kpis["avg_income"] == 0.0

    by_commute = compute_buy_rate_by(empty, "Commute Distance")
    assert by_commute.empty

    by_age = compute_age_group_buy_rate(empty)
    assert by_age.empty


def test_buy_rate_age_group_and_missing_summary():
    df = _sample_df()
    by_region = compute_buy_rate_by(df, "Region")
    assert set(by_region.columns) >= {"Region", "Total", "Yes", "Buy Rate (%)"}
    pac = by_region[by_region["Region"] == "Pacific"]["Buy Rate (%)"].iloc[0]
    assert pac == pytest.approx(100.0)

    age_grp = compute_age_group_buy_rate(df)
    assert not age_grp.empty
    assert "Age Group" in age_grp.columns

    miss = compute_missing_summary(df)
    assert set(miss["Column"]) == {"Gender", "Income"}
    assert (miss["Missing Count"] == 1).all()


def test_radar_profile_normalized_0_to_100():
    df = _sample_df()
    inp = pd.DataFrame([DEMO_PRESETS["likely_yes"]])
    radar = compute_radar_profile(df, inp)
    assert len(radar["metrics"]) == 4
    for key in ("customer", "buyer_avg", "non_buyer_avg"):
        assert len(radar[key]) == 4
        assert all(0.0 <= v <= 100.0 for v in radar[key])


def test_history_kpis_populated_and_empty():
    empty_kpis = compute_history_kpis(pd.DataFrame(columns=["Income", "Predicted_Result", "Timestamp"]))
    assert empty_kpis["total"] == 0
    assert empty_kpis["yes_pct"] == 0.0

    hist = pd.DataFrame([
        {"Income": 60000, "Predicted_Result": "Yes", "Timestamp": "2026-12-27 10:00:00"},
        {"Income": 40000, "Predicted_Result": "No", "Timestamp": "2026-12-27 10:05:00"},
    ])
    kpis = compute_history_kpis(hist)
    assert kpis["total"] == 2
    assert kpis["yes_count"] == 1
    assert kpis["no_count"] == 1
    assert kpis["yes_pct"] == pytest.approx(50.0)
    assert kpis["avg_income"] == pytest.approx(50000.0)


def test_history_kpis_yes_pct_matches_valid_donut_denominator():
    hist = pd.DataFrame([
        {"Income": 60000, "Predicted_Result": "Yes", "Timestamp": "2026-12-27 10:00:00"},
        {"Income": 50000, "Predicted_Result": "Yes", "Timestamp": "2026-12-27 10:01:00"},
        {"Income": 40000, "Predicted_Result": "No", "Timestamp": "2026-12-27 10:02:00"},
        {"Income": 50000, "Predicted_Result": "legacy_bad", "Timestamp": None},
    ])
    kpis = compute_history_kpis(hist)
    assert kpis["total"] == 4
    assert kpis["yes_count"] == 2
    assert kpis["no_count"] == 1
    assert kpis["yes_pct"] == pytest.approx((2 / 3) * 100.0)
    assert kpis["no_pct"] == pytest.approx((1 / 3) * 100.0)


def test_filter_dataset_supports_cross_filters():
    df = _sample_df()
    by_commute = filter_dataset(df, commutes=["0-1 Miles", "2-5 Miles"])
    assert len(by_commute) == 2

    by_occ = filter_dataset(df, occupations=["Professional"])
    assert len(by_occ) == 1
    assert by_occ.iloc[0]["ID"] == 1

    by_cars = filter_dataset(df, cars=[0, 1])
    assert len(by_cars) == 2


def test_compute_buy_rate_heatmap_and_empty():
    df = _sample_df()
    hm = compute_buy_rate_heatmap(
        df,
        row_col="Commute Distance",
        col_col="Cars",
        row_order=["0-1 Miles", "2-5 Miles", "5-10 Miles", "10+ Miles"],
        col_order=[0, 1, 2, 3],
    )
    assert hm["y_labels"] == ["0-1 Miles", "2-5 Miles", "5-10 Miles", "10+ Miles"]
    assert hm["x_labels"] == ["0 คัน", "1 คัน", "2 คัน", "3 คัน"]
    # Row 0 (0-1 Miles), Col 0 (0 cars) -> 1/1 = 100.0%
    assert hm["z"][0][0] == pytest.approx(100.0)
    assert hm["totals"][0][0] == 1
    assert hm["yes_counts"][0][0] == 1
    # Row 0, Col 1 -> empty cell (None)
    assert hm["z"][0][1] is None
    assert hm["totals"][0][1] == 0

    empty_hm = compute_buy_rate_heatmap(df.iloc[0:0], "Commute Distance", "Cars")
    assert empty_hm["x_labels"] == []
    assert empty_hm["y_labels"] == []
    assert empty_hm["z"] == []


def test_compute_dashboard_insights_real_and_empty():
    df = _sample_df()
    ins = compute_dashboard_insights(df)
    assert ins["total_rows"] == 4
    assert ins["low_sample_warning"] is True
    assert len(ins["highlights"]) >= 2

    empty_ins = compute_dashboard_insights(df.iloc[0:0])
    assert empty_ins["total_rows"] == 0
    assert empty_ins["low_sample_warning"] is False
    assert empty_ins["highlights"] == []


def test_analytics_edge_contracts_and_non_buyer_stats():
    df = _sample_df()
    kpis = compute_dataset_kpis(df)
    expected_comp = (df.size - int(df.isna().sum().sum())) / df.size * 100.0
    assert kpis["completeness_pct"] == pytest.approx(expected_comp)
    assert 90.0 < kpis["completeness_pct"] < 100.0

    df_na = df.copy()
    df_na.loc[0, "Region"] = None

    by_reg = compute_buy_rate_by(df_na, "Region")
    assert int(by_reg["Total"].sum()) == len(df_na) - 1

    empty_age = compute_age_group_buy_rate(df.iloc[0:0])
    assert list(empty_age.columns) == ["Age Group", "Total", "Yes", "No", "Buy Rate (%)"]

    empty_hist = compute_history_kpis(pd.DataFrame())
    assert empty_hist["yes_pct"] == 0.0
    assert empty_hist["no_pct"] == 0.0

    inp = pd.DataFrame([{"Income": 55000, "Age": 36, "Children": 1, "Cars": 1}])
    radar = compute_radar_profile(df, inp)
    assert max(radar["non_buyer_avg"]) > 0.0
    assert float(radar["raw_table"].iloc[0]["Non-Buyer Avg"]) > 0.0

    missing_hm = compute_buy_rate_heatmap(df, row_col="NoSuchCol", col_col="Cars")
    assert missing_hm["z"] == []

    ins = compute_dashboard_insights(df)
    assert any("รายได้" in h["label"] or "รายได้" in h["detail"] for h in ins["highlights"])


def test_analytics_exact_normalization_age_bins_and_yes_count():
    df = _sample_df()
    kpis = compute_dataset_kpis(df)
    assert kpis["yes_count"] == 2
    assert kpis["no_count"] == 2

    empty_hist = compute_history_kpis(pd.DataFrame())
    assert empty_hist["avg_income"] == 0.0

    age_df = compute_age_group_buy_rate(df)
    under_30 = age_df[age_df["Age Group"] == "< 30 ปี"]
    assert int(under_30["Total"].iloc[0]) == 1

    inp = pd.DataFrame([{"Income": 55000, "Age": 36, "Children": 1, "Cars": 1}])
    radar = compute_radar_profile(df, inp)
    inc = df["Income"].dropna()
    lo, hi = float(inc.min()), float(inc.max())
    assert radar["customer"][0] == pytest.approx(round((55000.0 - lo) / (hi - lo) * 100.0, 1))
    yes_inc = float(df.loc[df["Purchased Bike"] == "Yes", "Income"].dropna().mean())
    assert radar["buyer_avg"][0] == pytest.approx(round((yes_inc - lo) / (hi - lo) * 100.0, 1))


def test_analytics_missing_cols_boundaries_and_clean_indices():
    df = _sample_df()
    assert compute_buy_rate_by(df, "NoSuchCol").empty
    assert compute_age_group_buy_rate(df.drop(columns=["Age"])).empty

    by_reg = compute_buy_rate_by(df, "Region")
    assert "index" not in by_reg.columns
    assert int(by_reg["No"].sum()) == 2

    df_b = df.copy()
    df_b.loc[0, "Age"] = 29
    age_b = compute_age_group_buy_rate(df_b)
    assert "index" not in age_b.columns
    assert int(age_b.loc[age_b["Age Group"] == "< 30 ปี", "Total"].iloc[0]) >= 1

    miss = compute_missing_summary(df)
    assert "index" not in miss.columns

    yes_only = df[df["Purchased Bike"] == "Yes"].copy()
    ins_yes = compute_dashboard_insights(yes_only)
    assert not any(h["label"] == "ส่วนต่างรายได้เฉลี่ย" for h in ins_yes["highlights"])


def test_analytics_empty_kpi_missing_pct_heatmap_half_and_insight_signs():
    df = _sample_df()
    assert filter_dataset(df.iloc[0:0]).empty
    assert compute_dataset_kpis(df.iloc[0:0])["avg_age"] == 0.0

    miss = compute_missing_summary(df)
    assert float(miss["Missing (%)"].iloc[0]) == pytest.approx(25.0)

    # 2 rows in same cell (0-1 Miles, 0 Cars): 1 Yes, 1 No -> 50.0% (kills integer floor division)
    df_half = pd.concat([df, df.iloc[[0]].assign(**{"Purchased Bike": "No"})], ignore_index=True)
    hm_half = compute_buy_rate_heatmap(df_half, "Commute Distance", "Cars", row_order=["0-1 Miles"], col_order=[0])
    assert hm_half["z"][0][0] == pytest.approx(50.0)

    ins = compute_dashboard_insights(df)
    inc_hi = [h for h in ins["highlights"] if h["label"] == "ส่วนต่างรายได้เฉลี่ย"]
    assert len(inc_hi) == 1 and inc_hi[0]["value"].startswith("+")
    assert any(h["label"] == "จำนวนรถที่ซื้อสูงสุด" for h in ins["highlights"])
