import os
import shutil
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_FILE = os.path.join(BASE_DIR, "app.py")
REAL_CSV = os.path.join(BASE_DIR, "bike_buyers.csv")


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    csv_copy = tmp_path / "bike_buyers.csv"
    hist_copy = tmp_path / "prediction_history.csv"
    shutil.copyfile(REAL_CSV, csv_copy)
    monkeypatch.setenv("BIKE_DATA_PATH", str(csv_copy))
    monkeypatch.setenv("BIKE_HISTORY_PATH", str(hist_copy))
    return csv_copy, hist_copy


def test_app_has_4_modes_and_predict_preset_works(isolated_env):
    _, hist_copy = isolated_env
    at = AppTest.from_file(APP_FILE, default_timeout=30)
    at.run()
    assert not at.exception

    # Sidebar radio has 4 modes including new Infographic Dashboard
    radios = at.sidebar.radio
    assert len(radios) >= 1
    options = radios[0].options
    assert len(options) == 4
    assert any("แดชบอร์ด" in o for o in options)

    # Click Quick Demo Preset "likely_yes" then Predict
    preset_btn = [b for b in at.button if "ซื้อ (Yes)" in b.label][0]
    preset_btn.click().run()
    assert not at.exception

    predict_btn = [b for b in at.button if "ทำนายผล" in b.label][0]
    predict_btn.click().run()
    assert not at.exception
    assert hist_copy.exists()
    hist_df = pd.read_csv(hist_copy)
    assert len(hist_df) == 1
    assert hist_df["Predicted_Result"].iloc[0] == "Yes"


def test_dashboard_mode_renders_infographics(isolated_env):
    at = AppTest.from_file(APP_FILE, default_timeout=30)
    at.run()
    dash_opt = [o for o in at.sidebar.radio[0].options if "แดชบอร์ด" in o][0]
    at.sidebar.radio[0].set_value(dash_opt).run()
    assert not at.exception


def test_history_mode_safe_clear_and_table(isolated_env):
    _, hist_copy = isolated_env
    at = AppTest.from_file(APP_FILE, default_timeout=30)
    at.run()
    # Make 1 prediction first
    predict_btn = [b for b in at.button if "ทำนายผล" in b.label][0]
    predict_btn.click().run()
    assert hist_copy.exists()

    # Switch to History mode
    hist_opt = [o for o in at.sidebar.radio[0].options if "ประวัติ" in o][0]
    at.sidebar.radio[0].set_value(hist_opt).run()
    assert not at.exception

    # Confirm checkbox + Clear button
    confirm_cb = [c for c in at.checkbox if "ยืนยัน" in c.label][0]
    confirm_cb.set_value(True).run()
    clear_btn = [b for b in at.button if "ล้างประวัติ" in b.label][0]
    clear_btn.click().run()
    assert not at.exception
    assert not hist_copy.exists()


def test_admin_mode_tabs_cv_and_crud(isolated_env):
    csv_copy, _ = isolated_env
    orig_len = len(pd.read_csv(csv_copy))

    at = AppTest.from_file(APP_FILE, default_timeout=30)
    at.run()
    admin_opt = [o for o in at.sidebar.radio[0].options if "แอดมิน" in o][0]
    at.sidebar.radio[0].set_value(admin_opt).run()
    assert not at.exception
    assert len(at.tabs) == 4

    # Run Stratified 5-Fold CV
    cv_btn = [b for b in at.button if "Cross-Validation" in b.label][0]
    cv_btn.click().run()
    assert not at.exception

    # Add 1 customer row via form
    add_submit = [b for b in at.button if "บันทึกข้อมูล" in b.label][0]
    add_submit.click().run()
    assert not at.exception
    assert len(pd.read_csv(csv_copy)) == orig_len + 1

    # Delete 1 customer row via form
    del_submit = [b for b in at.button if "ยืนยันการลบ" in b.label][0]
    del_submit.click().run()
    assert not at.exception
    assert len(pd.read_csv(csv_copy)) == orig_len
