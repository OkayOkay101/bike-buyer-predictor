import os
import pandas as pd

from core.data_service import (
    FEATURE_COLUMNS,
    NUMERIC_FEATURES,
    CATEGORICAL_FEATURES,
    DEMO_PRESETS,
    load_dataset,
    save_dataset,
    add_customer_row,
    delete_customer_by_id,
    load_history,
    append_history,
    clear_history,
    file_signature,
)


def _sample_df():
    return pd.DataFrame([
        {
            "ID": 1001,
            "Marital Status": "Single",
            "Gender": "Male",
            "Income": 60000.0,
            "Children": 0.0,
            "Education": "Bachelors",
            "Occupation": "Professional",
            "Home Owner": "Yes",
            "Cars": 0.0,
            "Commute Distance": "0-1 Miles",
            "Region": "Pacific",
            "Age": 35.0,
            "Purchased Bike": "Yes",
        },
        {
            "ID": 1002,
            "Marital Status": "Married",
            "Gender": "Female",
            "Income": 30000.0,
            "Children": 4.0,
            "Education": "High School",
            "Occupation": "Manual",
            "Home Owner": "No",
            "Cars": 3.0,
            "Commute Distance": "10+ Miles",
            "Region": "North America",
            "Age": 60.0,
            "Purchased Bike": "No",
        },
    ])


def test_feature_constants_and_demo_presets_complete():
    assert len(FEATURE_COLUMNS) == 11
    assert set(NUMERIC_FEATURES) | set(CATEGORICAL_FEATURES) == set(FEATURE_COLUMNS)
    assert "likely_yes" in DEMO_PRESETS
    assert "likely_no" in DEMO_PRESETS
    for key in ("likely_yes", "likely_no"):
        assert set(DEMO_PRESETS[key].keys()) == set(FEATURE_COLUMNS)


def test_load_add_delete_dataset_preserves_schema(tmp_path):
    csv_path = tmp_path / "bike_buyers.csv"
    df = _sample_df()
    save_dataset(df, str(csv_path))

    loaded = load_dataset(str(csv_path))
    assert len(loaded) == 2
    assert list(loaded.columns) == list(df.columns)

    new_row = dict(DEMO_PRESETS["likely_yes"])
    new_row["ID"] = 1003
    new_row["Purchased Bike"] = "Yes"
    updated = add_customer_row(loaded, new_row, str(csv_path))
    assert len(updated) == 3
    assert 1003 in updated["ID"].tolist()

    after_del = delete_customer_by_id(updated, 1002, str(csv_path))
    assert len(after_del) == 2
    assert 1002 not in after_del["ID"].tolist()


def test_history_empty_missing_append_sort_clear(tmp_path):
    hist_path = tmp_path / "prediction_history.csv"
    empty = load_history(str(hist_path))
    assert empty.empty
    assert "Predicted_Result" in empty.columns
    assert "Timestamp" in empty.columns

    # Empty 0-byte or header-only file
    hist_path.write_text("", encoding="utf-8")
    assert load_history(str(hist_path)).empty

    inp = pd.DataFrame([DEMO_PRESETS["likely_yes"]])
    append_history(inp, "Yes", str(hist_path))
    append_history(pd.DataFrame([DEMO_PRESETS["likely_no"]]), "No", str(hist_path))

    hist = load_history(str(hist_path))
    assert len(hist) == 2
    assert set(hist["Predicted_Result"]) == {"Yes", "No"}

    clear_history(str(hist_path))
    assert not os.path.exists(hist_path)


def test_file_signature_changes_on_write(tmp_path):
    p = tmp_path / "data.csv"
    assert file_signature(str(p)) == (0, 0)
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    sig1 = file_signature(str(p))
    p.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    sig2 = file_signature(str(p))
    assert sig1 != sig2


def test_commute_order_presets_and_history_sort_descending(tmp_path):
    from core.data_service import COMMUTE_ORDER

    assert COMMUTE_ORDER == ["0-1 Miles", "1-2 Miles", "2-5 Miles", "5-10 Miles", "10+ Miles"]
    assert DEMO_PRESETS["likely_yes"]["Income"] > 0
    assert DEMO_PRESETS["likely_no"]["Income"] > 0

    hist_path = tmp_path / "hist_sort.csv"
    df_h = pd.DataFrame(
        [
            {**DEMO_PRESETS["likely_yes"], "Predicted_Result": "Yes", "Timestamp": "2026-01-01 08:00:00"},
            {**DEMO_PRESETS["likely_no"], "Predicted_Result": "No", "Timestamp": "2026-01-02 09:30:00"},
        ]
    )
    df_h.to_csv(hist_path, index=False)
    loaded = load_history(str(hist_path))
    assert loaded["Timestamp"].iloc[0] == "2026-01-02 09:30:00"
    assert loaded["Timestamp"].iloc[1] == "2026-01-01 08:00:00"


def test_delete_customer_persists_to_disk(tmp_path):
    csv_path = tmp_path / "persist_del.csv"
    df = _sample_df()
    save_dataset(df, str(csv_path))
    delete_customer_by_id(df, 1002, str(csv_path))
    reloaded = load_dataset(str(csv_path))
    assert 1002 not in reloaded["ID"].tolist()
    assert len(reloaded) == 1


def test_crud_indices_and_history_csv_no_unnamed_index(tmp_path):
    csv_path = tmp_path / "idx_check.csv"
    df = _sample_df()
    save_dataset(df, str(csv_path))

    new_row = {**DEMO_PRESETS["likely_yes"], "ID": 9999, "Purchased Bike": "Yes"}
    added = add_customer_row(df, new_row, str(csv_path))
    assert list(added.index) == list(range(len(added)))
    assert "index" not in added.columns

    removed = delete_customer_by_id(added, 1002, str(csv_path))
    assert list(removed.index) == list(range(len(removed)))
    assert "index" not in removed.columns

    hist_path = tmp_path / "idx_hist.csv"
    append_history(pd.DataFrame([DEMO_PRESETS["likely_yes"]]), "Yes", str(hist_path))
    loaded = load_history(str(hist_path))
    assert "Unnamed: 0" not in loaded.columns


def test_feature_and_history_column_ordering():
    from core.data_service import HISTORY_COLUMNS

    assert NUMERIC_FEATURES == ["Income", "Children", "Cars", "Age"]
    assert HISTORY_COLUMNS[-2:] == ["Predicted_Result", "Timestamp"]
