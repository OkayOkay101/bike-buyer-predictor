# Implementation Plan: Bike Buyer Predictor — UI/UX & Infographic Revamp (v2.0)

- **Goal:** Revamp `03_โค้ด_BikeBuyer/` into a clean, modular, presentation-ready Streamlit + Plotly Modern Clean Light web app with 4 modes (Prediction + Explainability, Interactive Infographic Dashboard, History Analytics, 4-Tab Admin), full Tier 3 TDD/Mutation code verification, and live Browser UX/UI visual verification.
- **Architecture:** Decompose `app.py` into `core/` (`data_service.py`, `model_service.py`, `analytics.py`), `charts/plotly_charts.py`, `ui/theme.py`, and thin `app.py`, keeping `confidence.py` and CSV schemas 100% backward-compatible.
- **Tech Stack:** Python 3.12+, Streamlit `>=1.66.1`, Pandas `>=2.2.3`, Scikit-learn `>=1.9.1`, Plotly `>=5.0.0`, Pytest (`pytest` + `streamlit.testing.v1.AppTest`).
- **Spec:** `docs/superpowers/specs/2026-12-27-ui-infographic-revamp-design.md`
- **ADR:** `docs/adr/0001-modular-ui-plotly-revamp.md`

---

## Global Constraints
- `bike_buyers.csv` and `prediction_history.csv` column schemas MUST remain unchanged.
- Default KNN hyperparameters MUST remain `n_neighbors=18`, `weights='distance'` with median `SimpleImputer` + `StandardScaler` (numeric) and most_frequent `SimpleImputer` + `OneHotEncoder(handle_unknown='ignore')` (categorical).
- All 12 functional requirements in `ขอบเขต50_100_ร่าง_20261208.docx` MUST continue to pass without Admin password gating.
- Every KPI and chart MUST be computed dynamically from real data/sklearn outputs (zero hardcoded metrics).
- `confidence.py` and `test_confidence.py` MUST remain intact and passing.

## Review Focus (5 Likely Failure Modes & Owning Tests)
1. **Zero-distance (`d = 0.0`) exact match in `K=18` distance-weighted voting:** `1/d` would raise `ZeroDivisionError` or produce `inf`/`NaN` weights. → Owned by **Task 2** (`test_explain_prediction_handles_zero_distance_exact_match`).
2. **Empty filter result (0 rows) in Infographic Dashboard:** Filtering by an empty Region/Gender combination or narrow Age range could cause division-by-zero in Buy Rate % or empty Plotly traces. → Owned by **Task 3** (`test_analytics_handles_empty_filtered_dataframe`).
3. **Missing / corrupted / empty `prediction_history.csv`:** First-run (no file) or 0-row CSV must render graceful empty state and valid KPIs without `KeyError`. → Owned by **Task 1 & Task 3** (`test_history_empty_and_missing_file`).
4. **Stale model cache after Admin Add/Delete CSV mutation:** Caching model without file `(mtime_ns, size)` key would serve stale training data after Add/Delete. → Owned by **Task 2** (`test_model_cache_key_changes_when_csv_mutates`).
5. **Visual layout regressions (truncated buttons, clipped columns, below-the-fold overflow at `1280x800`):** Verified via **Task 6** (Live Browser Visual UX/UI Audit with screenshots across all 4 modes).

## Beyond the Spec
- Update `docs/adr/0001-modular-ui-plotly-revamp.md` status from `Proposed` to `Accepted` on implementation start.
- Add `plotly>=5.0.0` to `requirements.txt`.

---

## Tasks (Thin Vertical Slices, Risk-First Order)

### Task 1: Data Service & Demo Presets (`core/data_service.py`)
- **Files:** `core/__init__.py`, `core/data_service.py`, `tests/test_data_service.py`
- **Interfaces:**
  - `Consumes:` `bike_buyers.csv`, `prediction_history.csv` paths
  - `Produces:` `FEATURE_COLUMNS`, `NUMERIC_FEATURES`, `CATEGORICAL_FEATURES`, `DEMO_PRESETS`, `load_dataset(path)`, `save_dataset(df, path)`, `add_customer_row(df, row_dict, path)`, `delete_customer_by_id(df, customer_id, path)`, `load_history(path)`, `append_history(input_df, prediction, path)`, `clear_history(path)`, `file_signature(path)`
- **Steps:**
  1. Write failing unit tests in `tests/test_data_service.py` covering CSV load/add/delete, history append/sort/clear/missing-file, and demo preset schema completeness.
  2. Run `pytest tests/test_data_service.py` → verify FAIL.
  3. Implement `core/data_service.py` with structured `logging`.
  4. Run `pytest tests/test_data_service.py` → verify PASS.

### Task 2: Model Service, Caching & `K=18` Explainability (`core/model_service.py`)
- **Files:** `core/model_service.py`, `tests/test_model_service.py`
- **Interfaces:**
  - `Consumes:` `df` from `core/data_service.py`, `confidence.get_confidence`
  - `Produces:` `build_and_fit_model(df)`, `predict_with_explanation(model, df, input_df)` (returns `{prediction, proba, confidence, vote_yes, vote_no, vote_yes_pct, vote_no_pct, neighbors_df}` handling `d=0` safely), `run_stratified_cv(model, df, n_splits=5)`, `run_grid_search(model, df, k_range=range(1, 31))` (returns `{best_k, best_weights, best_score, curve_df}`)
- **Steps:**
  1. Write failing unit tests in `tests/test_model_service.py` covering exact `d=0` zero-distance handling, `K=18` neighbor extraction, vote percentage sum = 100%, Stratified K-Fold output shape, GridSearchCV `curve_df` completeness, and cache-key invalidation.
  2. Run `pytest tests/test_model_service.py` → verify FAIL.
  3. Implement `core/model_service.py` with structured `logging`.
  4. Run `pytest tests/test_model_service.py` → verify PASS.

### Task 3: Analytics Engine (`core/analytics.py`)
- **Files:** `core/analytics.py`, `tests/test_analytics.py`
- **Interfaces:**
  - `Consumes:` `bike_buyers` DataFrame, `history` DataFrame, `input_df`
  - `Produces:` `filter_dataset(df, regions, genders, age_range)`, `compute_dataset_kpis(df)`, `compute_buy_rate_by(df, col, order=None)`, `compute_age_group_buy_rate(df)`, `compute_missing_summary(df)`, `compute_radar_profile(df, input_df)`, `compute_history_kpis(history_df)`
- **Steps:**
  1. Write failing unit tests in `tests/test_analytics.py` covering filtering, KPI accuracy, empty DataFrame safety, age-group bucketing, radar normalization `[0, 100]`, and history KPIs (including empty history).
  2. Run `pytest tests/test_analytics.py` → verify FAIL.
  3. Implement `core/analytics.py`.
  4. Run `pytest tests/test_analytics.py` → verify PASS.

### Task 4: Plotly Charts & Modern Clean Light Theme (`charts/plotly_charts.py`, `ui/theme.py`)
- **Files:** `charts/__init__.py`, `charts/plotly_charts.py`, `ui/__init__.py`, `ui/theme.py`, `tests/test_charts.py`, `requirements.txt`
- **Interfaces:**
  - `Consumes:` Aggregated DataFrames/dicts from `core/analytics.py` and `core/model_service.py`
  - `Produces:` `PALETTE`, `make_confidence_gauge(...)`, `make_vote_breakdown_bar(...)`, `make_radar_comparison(...)`, `make_target_donut(...)`, `make_buy_rate_bar(...)`, `make_income_distribution(...)`, `make_missing_values_bar(...)`, `make_cv_folds_bar(...)`, `make_grid_search_curve(...)`, `make_history_timeline(...)`; plus `inject_theme_css()`, `render_kpi_card(...)`, `render_section_header(...)`
- **Steps:**
  1. Write failing tests in `tests/test_charts.py` verifying every chart function returns a valid `plotly.graph_objects.Figure` with non-empty data (and handles empty inputs gracefully without raising).
  2. Run `pytest tests/test_charts.py` → verify FAIL.
  3. Implement `charts/plotly_charts.py`, `ui/theme.py`, and add `plotly>=5.0.0` to `requirements.txt`.
  4. Run `pytest tests/test_charts.py` → verify PASS.

### Task 5: Revamped 4-Mode `app.py` & `Streamlit AppTest` E2E Suite
- **Files:** `app.py`, `tests/test_app_e2e.py`
- **Interfaces:**
  - `Consumes:` `core/*`, `charts/plotly_charts.py`, `ui/theme.py`, `confidence.py`
  - `Produces:` Complete 4-mode Streamlit application with `@st.cache_resource` keyed by CSV signature, Quick Demo Presets, Explainability Panel, Interactive Dashboard, History Analytics + Safe Clear + Export CSV, and 4-Tab Admin with Record Preview Delete.
- **Steps:**
  1. Write failing `Streamlit AppTest` E2E tests in `tests/test_app_e2e.py` (running on isolated `tmp_path` copies of CSVs so real data is never polluted) covering all 4 modes + all 12 core requirements + Demo Presets + Safe Clear + CRUD preview/delete.
  2. Run `pytest tests/test_app_e2e.py` → verify FAIL.
  3. Implement revamped `app.py` (cleanly delegating all logic to `core/`, `charts/`, `ui/`).
  4. Run full `pytest` (including `test_confidence.py`) → verify 100% PASS.

### Task 6: Dual-Track Tier 3 Verification (Code + Visual UX/UI)
- **Track A (Code & Mutation & Review):**
  - Run full `pytest -v` across all unit & AppTest E2E suites.
  - Run targeted mutation checks on `core/model_service.py` and `core/analytics.py` to confirm tests catch logic mutants.
  - Run independent Code Review / T3 Judge check (via `fusion_review` / subagent) verifying spec compliance, zero slop, zero schema drift.
- **Track B (Live Visual UX/UI Browser Audit):**
  - Restart live Streamlit server on `http://localhost:8501`.
  - Dispatch `browser` subagent to inspect all 4 modes, click Quick Demo Preset + Predict, test Dashboard interactive filter, inspect History & all 4 Admin tabs at `1280x800`, and capture verification screenshots.
  - Inspect screenshots directly to verify zero truncated buttons, zero clipped columns, crisp Modern Clean Light cards, and readable Plotly charts; fix any visual defect found and re-verify.
- **Handoff:** Update `STATE.md` (`<=3 KB`) and report verified results in Thai.
