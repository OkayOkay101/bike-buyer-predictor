# Bike Buyer Predictor

Streamlit web application for predicting customer bike purchases using a scikit-learn K-Nearest Neighbors (`KNeighborsClassifier`) pipeline.

**Language:** English | [ภาษาไทย](README_TH.md) · **Details:** [Architecture & Model Guide](docs/architecture.md)

## Requirements

- Python 3.12+ (verified on Python 3.12.10)
- `streamlit` (`1.66.1`), `pandas` (`2.2.3`), `scikit-learn` (`1.9.1`) — see [requirements.txt](requirements.txt)

## Install & Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

Run the Streamlit app from the project root:

```bash
streamlit run app.py
```

The sidebar provides three modes:
1. **User Mode**: Enter 11 customer attributes to predict `Purchased Bike` (`Yes`/`No`) and append results to `prediction_history.csv`.
2. **History Mode**: View past predictions sorted by `Timestamp` (newest first) or clear `prediction_history.csv`.
3. **Admin Mode**: Inspect `bike_buyers.csv`, run Stratified K-Fold Cross-Validation (`K` = 2–10), tune `n_neighbors` (1–30) and `weights` via `GridSearchCV`, and add or delete records by `ID`.

## Configuration

Paths and model defaults are defined in [app.py](app.py):
- `FILE_PATH`: `bike_buyers.csv` (training dataset)
- `HISTORY_PATH`: `prediction_history.csv` (prediction log)
- Model: `KNeighborsClassifier(n_neighbors=18, weights='distance')`

## Tests & Evaluation

No automated unit test suite is present. Syntax (`python -m py_compile app.py`) and all three Streamlit UI modes (`http://localhost:8501`) were verified; model accuracy is evaluated in **Admin Mode** via `StratifiedKFold` (5-fold: `68.76% ± 2.23%`) and `GridSearchCV` (best `K=18`, `distance`, `68.97%`).

## Project Layout

```text
├── app.py                     # Main Streamlit app and KNN pipeline
├── bike_buyers.csv            # Customer dataset (1,002 records)
├── prediction_history.csv     # Saved prediction log
├── requirements.txt           # Python dependencies
├── README.md                  # English documentation
├── README_TH.md               # Thai documentation
├── llms.txt                   # AI-friendly documentation index
└── docs/
    └── architecture.md        # Pipeline, features, and mode details
```

## Status

Private project repository. No license file is included.
