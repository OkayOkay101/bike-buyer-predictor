# ADR-0001: Modular Architecture & Plotly Visualization Layer for Bike Buyer Predictor v2.0

- **Status:** Accepted
- **Date:** 2026-12-27
- **Tier:** T3

## Context
`app.py` currently combines CSV I/O, sklearn model fitting (un-cached on every rerun), prediction logic, and raw Streamlit UI in a single 286-line file with zero charts or visual analytics. We need to add a full EDA Infographic Dashboard, individual KNN explainability (`K=18` distance-weighted neighbors + Radar comparison + Gauge), Admin CV/GridSearchCV charts, and a Modern Clean Light visual theme—while preserving 100% compatibility with the 12 core exam requirements and CSV schemas.

## Decision
1. **Modular Split:** Decompose into `core/` (`data_service.py`, `model_service.py`, `analytics.py`), `charts/` (`plotly_charts.py`), `ui/` (`theme.py`), and thin `app.py`, keeping `confidence.py` intact for backward compatibility.
2. **Charting Library:** Use **Plotly** (`plotly.graph_objects` / `plotly.express`, already installed at `7.1.0`) for all interactive infographics, gauges, radar charts, and model evaluation curves.
3. **Caching Strategy:** Cache CSV loading and KNN pipeline fitting keyed by file `(path, mtime_ns, size)` so normal UI interactions are instant while Admin Add/Delete immediately invalidates the cache on CSV write.
4. **Navigation:** Keep single-file Sidebar Radio navigation (4 modes, default = Mode 1) and organize Admin Mode into 4 `st.tabs` rather than switching to Streamlit Multipage (`pages/`).
5. **Security Boundary (Explicit Deferral):** Keep Admin Mode open without password authentication to maintain 100% compatibility with existing AppTest scenarios and live exam demos; mitigate accidental destructive actions via record preview (Delete) and explicit confirmation (Clear History).

## Consequences
- **Positive:** Pure functions in `core/` and `charts/` enable fast TDD, high mutation test coverage, and parallel subagent development; cached model eliminates rerun lag; Plotly delivers interactive, hoverable infographics suitable for projector presentation.
- **Negative / Trade-offs:** Adds `plotly` to `requirements.txt` (requires syncing to Portable Python later); slightly more files than a single-script app.
- **Reversibility:** High — all CSV schemas and `app.py` entry command (`streamlit run app.py`) remain unchanged.
