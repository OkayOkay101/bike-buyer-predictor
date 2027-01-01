# Design Spec: Bike Buyer Predictor — UI/UX & Infographic Revamp (v2.0)

- **Date:** 2026-12-27
- **Tier:** T3 (High-Stakes — Full TDD + Mutation on changed logic + Visual UX/UI Browser Audit + T3 Judge)
- **Scope:** `c:\Users\Smart\Documents\school\Project ศุกร์ เอกสาร\03_โค้ด_BikeBuyer\`
- **ADR:** `docs/adr/0001-modular-ui-plotly-revamp.md`

---

## 1. Intent & Why Now
The current `app.py` (286 lines) satisfies all 12 functional requirements for the 100% defense, but visually it is stock Streamlit with **zero charts or data infographics**, unbalanced forms, clipped tables, a truncated delete button (`🚨 ยืนยันกา...`), and no model caching. The advisor requested rich data infographics and a polished, presentation-ready GUI before the 100% defense.

## 2. Goals, Non-Goals & Anti-Goals
### Goals (In-Scope)
1. **Modern Clean Light Theme (`ui/theme.py`):** Clean light canvas (`#F8FAFC`), crisp elevated white cards (`#FFFFFF`, subtle border `#E2E8F0` & shadow), primary accent Ocean Blue (`#2563EB`) + Emerald (`#10B981`) for "Yes" / Coral Red (`#EF4444`) for "No", readable typography optimized for exam projector viewing, plus Sidebar branding + live dataset/model status card (`1,002 rows`, `K=18`, `distance`).
2. **4 Navigation Modes (Sidebar Radio, default = Mode 1):**
   - **Mode 1 (`🚴‍♂️ โหมดผู้ใช้ (ทำนายผล)` — Default Landing):**
     - Compact hero header + Quick KPI strip (Dataset size, Baseline Buy Rate %, Active `K=18`).
     - **Quick Demo Presets** (2 one-click buttons: "เคสตัวอย่าง: แนวโน้มซื้อ (Yes)" and "เคสตัวอย่าง: แนวโน้มไม่ซื้อ (No)" + Reset) so live exam demos require zero manual typing.
     - Balanced grouped form (e.g., 2 clean cards: "ข้อมูลส่วนตัว & ครอบครัว" vs. "การเงิน & การเดินทาง") with clear bilingual labels, units (`USD/ปี` for Income), and submit button visible without awkward scrolling on `1280x800`.
     - **Prediction Explainability Panel** (shown after prediction):
       - Result Banner + **Confidence Gauge Chart** (Plotly indicator 0–100%).
       - **Nearest Neighbors `K=18` Explainability:** Distance-weighted vote bar (`1/d` sum for Yes vs No, handling `d=0` safely) + expandable table of the 18 nearest historical customers with distance and actual label.
       - **Radar / Profile Comparison Chart:** Normalized comparison of the input customer (`Income`, `Age`, `Children`, `Cars`) against the dataset's Buyer (`Yes`) vs. Non-Buyer (`No`) averages.
   - **Mode 2 (`📊 แดชบอร์ดอินโฟกราฟิก` — NEW):**
     - **Interactive Filter Bar:** Region (multiselect), Gender (multiselect), Age range slider — updates KPIs and all charts live.
     - **KPI Row (4 Cards):** Total Filtered Customers, Buyer Count & Buy Rate (%), Avg Income (Buyers vs Non-Buyers), Avg Age & Missing-Value Health %.
     - **Infographic Charts (Plotly, responsive 2-column grid):**
       1. Target Split Donut (`Purchased Bike`: Yes vs No).
       2. Purchase Rate (%) by **Commute Distance** (ordered horizontal bar).
       3. Purchase Rate (%) by **Region** & **Occupation** (grouped/bar chart).
       4. **Income Distribution** by Purchase Outcome (box/violin or overlapping histogram).
       5. **Age & Cars Impact** (purchase rate by Age Group + by Number of Cars).
       6. **Data Quality Snapshot** (missing values per column bar/summary).
   - **Mode 3 (`📜 ประวัติการทำนาย`):**
     - **KPI Row (4 Cards):** Total Predictions, Predicted Yes (count & %), Predicted No (count & %), Avg Predicted Customer Income.
     - **History Charts:** Yes/No Donut Chart + Predictions over Time (bar/line) when ≥2 records exist.
     - **Data Controls:** Filter by `Predicted_Result` (All / Yes / No), `st.download_button` (Export CSV), clean dataframe with `Predicted_Result` and `Timestamp` moved to the front columns so they are never clipped off-screen.
     - **Safe Clear Action:** Two-step confirmation (checkbox or confirm toggle) before deleting `prediction_history.csv`.
   - **Mode 4 (`🔒 โหมดแอดมิน (จัดการข้อมูล)`):**
     - Reorganized into **4 clean `st.tabs`** (eliminates long vertical scroll fatigue):
       1. `📋 ชุดข้อมูลฝึกสอน (Training Data)` — KPI summary, search/filter by ID/Region/Outcome, missing-value count, full dataframe.
       2. `🧪 ประเมินโมเดล (Stratified K-Fold)` — Fold slider (2–10), Mean/Std/Min/Max KPI cards, **Plotly Bar Chart per Fold with Mean Accuracy dashed reference line**, plus clean table.
       3. `🎯 ค้นหาค่า K (GridSearchCV)` — Best K / Best Weight / Best Score KPI cards + **Plotly Line Chart (`K=1..30` Accuracy curve comparing `uniform` vs `distance` with Best K star marker)**.
       4. `✏️ เพิ่ม / ลบข้อมูล (CRUD)` — Balanced bilingual Add form + Safe Delete section showing a **live preview card of the selected customer ID** before deletion, with full non-truncated button text (`🗑️ ยืนยันการลบข้อมูล`).
3. **Code Architecture & Caching:**
   - Split monolith `app.py` into clean testable modules:
     - `core/data_service.py`: CSV load/save, history load/append/clear, safe schema handling, demo presets.
     - `core/model_service.py`: Cached KNN pipeline builder, prediction + confidence, **exact `K=18` neighbor extraction & `1/d` distance-weighted vote breakdown**, Stratified K-Fold runner (returns structured dict), GridSearchCV runner (returns full `K=1..30` curve data).
     - `core/analytics.py`: Interactive filtering, KPI calculations, EDA aggregations (commute, region, occupation, age groups, cars, income, missing values), customer-vs-average radar normalization, history KPIs.
     - `charts/plotly_charts.py`: Pure functions returning `plotly.graph_objects.Figure` styled with the shared Modern Clean Light palette.
     - `ui/theme.py`: CSS injection + reusable HTML KPI card / section header helpers.
     - `confidence.py`: Retained intact for backward compatibility (`test_confidence.py` keeps passing).
     - `app.py`: Thin Streamlit composition layer wiring the 4 modes.

### Non-Goals / Out-of-Scope
- Modifying `bike_buyers.csv` or `prediction_history.csv` column schemas.
- Adding Admin authentication / password lock (explicitly excluded per user decision to preserve 100% demo & AppTest compatibility).
- Syncing `KNN_BikeBuyer_Portable/` (deferred until after `03_โค้ด_BikeBuyer/` is verified).
- Rebuilding the Word thesis book (`เล่มสมบูรณ์_V1/V2`) in this task.

### Anti-Goals
- Never fabricate/hardcode metrics — every KPI and chart must compute dynamically from the real `bike_buyers.csv` / `prediction_history.csv` / sklearn outputs.
- Never break any of the 12 core requirements in `ขอบเขต50_100_ร่าง_20261208.docx`.

## 3. Global Constraints & Compatibility Contracts
- **CSV Schemas (immutable):**
  - `bike_buyers.csv`: `ID, Marital Status, Gender, Income, Children, Education, Occupation, Home Owner, Cars, Commute Distance, Region, Age, Purchased Bike`
  - `prediction_history.csv`: 11 feature columns + `Predicted_Result`, `Timestamp`
- **Model Hyperparameters (immutable default):** `KNeighborsClassifier(n_neighbors=18, weights='distance')`, `StandardScaler` + median `SimpleImputer` for numeric, `OneHotEncoder(handle_unknown='ignore')` + most_frequent `SimpleImputer` for categorical.
- **Dependencies:** `streamlit>=1.66.1`, `pandas>=2.2.3`, `scikit-learn>=1.9.1`, `plotly>=5.0.0` (machine has `plotly 7.1.0`).
- **Observability (T3):** Structured Python `logging` on data load, prediction, CV/GridSearch timing, and CRUD mutations.

## 4. Chosen Approach
**Modular Architecture (`core/` + `charts/` + `ui/` + `app.py` + `tests/`)** — chosen over single-file/light-modular and native multipage because it isolates pure data/model/chart logic for strict TDD & mutation testing while keeping the familiar Sidebar Radio navigation and single-entry `streamlit run app.py`.

## 5. Acceptance Criteria (BDD Given-When-Then)
1. **Given** the app opens at `http://localhost:8501`, **When** Mode 1 loads, **Then** the user sees the Modern Clean Light theme, sidebar status card, Quick Demo Presets, balanced 11-input form, and submit button without broken layout or text truncation at `1280x800`.
2. **Given** a user clicks a Quick Demo Preset and clicks `🔍 ทำนายผล`, **When** prediction completes, **Then** the result banner, Confidence Gauge, Nearest `K=18` distance-weighted vote breakdown, and Radar profile comparison render accurately and 1 row is appended to `prediction_history.csv`.
3. **Given** a user opens `📊 แดชบอร์ดอินโฟกราฟิก`, **When** they change Region/Gender/Age filters, **Then** all KPI cards and all 6 Plotly infographic charts update dynamically (and handle 0-row filter gracefully without crashing).
4. **Given** a user opens `📜 ประวัติการทำนาย`, **When** history exists, **Then** KPI cards, Donut chart, CSV download button, filter, and non-clipped table (`Predicted_Result` & `Timestamp` visible immediately) render, and clearing requires explicit confirmation.
5. **Given** an admin opens `🔒 โหมดแอดมิน (จัดการข้อมูล)`, **When** they use each of the 4 tabs (Data, Stratified K-Fold with bar chart, GridSearchCV with `K=1..30` curve, CRUD with preview + non-truncated delete button), **Then** all 12 core features work end-to-end and pass `Streamlit AppTest`.

## 6. Dual-Track Verification (Tier 3)
- **Track A (Code Quality & Correctness):** Unit tests (TDD) for `core/` and `charts/` + `Streamlit AppTest` E2E suite + Mutation testing on core logic + CLI lint/type check + T3 Judge review.
- **Track B (Visual UX/UI Inspection):** Live browser verification across all 4 modes & interactive states on `http://localhost:8501` at `1280x800`, inspecting screenshots to verify zero clipping, zero truncated buttons, readable Thai typography, and clean Plotly chart rendering.
