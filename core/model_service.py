import logging
import time
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from confidence import get_confidence
from core.data_service import CATEGORICAL_FEATURES, FEATURE_COLUMNS, NUMERIC_FEATURES

logger = logging.getLogger("bike_buyer.model")

DEFAULT_K = 18
DEFAULT_WEIGHTS = "distance"


def _build_preprocessor() -> ColumnTransformer:
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ]
    )


def build_and_fit_model(
    df: pd.DataFrame,
    n_neighbors: int = DEFAULT_K,
    weights: str = DEFAULT_WEIGHTS,
) -> Pipeline:
    t0 = time.perf_counter()
    X = df[FEATURE_COLUMNS]
    y = df["Purchased Bike"]
    model = Pipeline(
        steps=[
            ("preprocessor", _build_preprocessor()),
            ("classifier", KNeighborsClassifier(n_neighbors=n_neighbors, weights=weights)),
        ]
    )
    model.fit(X, y)
    logger.info(
        "Fitted KNN model K=%d weights=%s rows=%d in %.3fs",
        n_neighbors,
        weights,
        len(df),
        time.perf_counter() - t0,
    )
    return model


def predict_with_explanation(
    model: Pipeline,
    df: pd.DataFrame,
    input_df: pd.DataFrame,
) -> dict:
    """Predict purchase likelihood and extract exact K nearest neighbors & 1/d votes."""
    features = input_df[FEATURE_COLUMNS]
    proba = model.predict_proba(features)[0]
    prediction = str(model.predict(features)[0])
    conf = get_confidence(proba)

    preprocessor = model.named_steps["preprocessor"]
    clf: KNeighborsClassifier = model.named_steps["classifier"]
    x_trans = preprocessor.transform(features)
    distances, indices = clf.kneighbors(x_trans)
    dists = distances[0]
    idxs = indices[0]

    neighbors = df.iloc[idxs].copy().reset_index(drop=True)
    neighbors.insert(0, "Rank", range(1, len(neighbors) + 1))
    neighbors["Distance"] = np.round(dists, 4)

    zero_mask = np.isclose(dists, 0.0, atol=1e-12)
    if np.any(zero_mask):
        # Exact match(es): sklearn gives weight 1.0 to zero-distance points and 0.0 to others
        raw_weights = np.where(zero_mask, 1.0, 0.0)
    else:
        raw_weights = 1.0 / dists

    neighbors["Weight"] = np.round(raw_weights, 4)
    yes_mask = neighbors["Purchased Bike"] == "Yes"
    vote_yes = float(raw_weights[yes_mask.to_numpy()].sum())
    vote_no = float(raw_weights[~yes_mask.to_numpy()].sum())
    total_vote = vote_yes + vote_no

    if total_vote > 0:
        vote_yes_pct = (vote_yes / total_vote) * 100.0
        vote_no_pct = (vote_no / total_vote) * 100.0
    else:
        vote_yes_pct = 50.0
        vote_no_pct = 50.0

    display_cols = [
        c
        for c in [
            "Rank",
            "ID",
            "Purchased Bike",
            "Distance",
            "Weight",
            "Income",
            "Age",
            "Commute Distance",
            "Cars",
            "Region",
            "Occupation",
        ]
        if c in neighbors.columns
    ]

    logger.info(
        "Predicted=%s confidence=%.2f%% yes_vote=%.2f%% no_vote=%.2f%%",
        prediction,
        conf,
        vote_yes_pct,
        vote_no_pct,
    )
    return {
        "prediction": prediction,
        "proba": proba,
        "confidence": conf,
        "vote_yes": vote_yes,
        "vote_no": vote_no,
        "vote_yes_pct": vote_yes_pct,
        "vote_no_pct": vote_no_pct,
        "neighbors_df": neighbors[display_cols],
    }


def run_stratified_cv(model: Pipeline, df: pd.DataFrame, n_splits: int = 5) -> dict:
    t0 = time.perf_counter()
    X = df[FEATURE_COLUMNS]
    y = df["Purchased Bike"]
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    scores = cross_val_score(model, X, y, cv=skf, scoring="accuracy") * 100.0

    fold_df = pd.DataFrame(
        {
            "Fold": [f"Fold {i + 1}" for i in range(n_splits)],
            "Accuracy (%)": np.round(scores, 2),
        }
    )
    logger.info(
        "Stratified %d-Fold CV mean=%.2f%% std=%.2f%% in %.3fs",
        n_splits,
        scores.mean(),
        scores.std(),
        time.perf_counter() - t0,
    )
    return {
        "n_splits": n_splits,
        "mean_accuracy": float(scores.mean()),
        "std_accuracy": float(scores.std()),
        "min_accuracy": float(scores.min()),
        "max_accuracy": float(scores.max()),
        "fold_df": fold_df,
    }


def run_grid_search(
    model: Pipeline | None,
    df: pd.DataFrame,
    k_range=range(1, 31),
    cv: int = 5,
) -> dict:
    _ = model
    t0 = time.perf_counter()
    X = df[FEATURE_COLUMNS]
    y = df["Purchased Bike"]
    tune_model = Pipeline(
        steps=[
            ("preprocessor", _build_preprocessor()),
            ("classifier", KNeighborsClassifier()),
        ]
    )
    param_grid = {
        "classifier__n_neighbors": list(k_range),
        "classifier__weights": ["uniform", "distance"],
    }
    gs = GridSearchCV(tune_model, param_grid, cv=cv, scoring="accuracy", n_jobs=-1)
    gs.fit(X, y)

    cv_res = gs.cv_results_
    curve_df = pd.DataFrame(
        {
            "K": [int(p["classifier__n_neighbors"]) for p in cv_res["params"]],
            "Weights": [str(p["classifier__weights"]) for p in cv_res["params"]],
            "Accuracy (%)": np.round(cv_res["mean_test_score"] * 100.0, 2),
        }
    ).sort_values(by=["Weights", "K"]).reset_index(drop=True)

    best_k = int(gs.best_params_["classifier__n_neighbors"])
    best_weights = str(gs.best_params_["classifier__weights"])
    best_score = float(gs.best_score_ * 100.0)
    logger.info(
        "GridSearchCV best_k=%d weights=%s acc=%.2f%% in %.3fs",
        best_k,
        best_weights,
        best_score,
        time.perf_counter() - t0,
    )
    return {
        "best_k": best_k,
        "best_weights": best_weights,
        "best_score": best_score,
        "curve_df": curve_df,
    }


def _to_dense(matrix) -> np.ndarray:
    return matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)


def build_pca_projection(model: Pipeline, df: pd.DataFrame) -> dict:
    """Fit a 2D PCA projection on the model's exact preprocessed feature space."""
    preprocessor = model.named_steps["preprocessor"]
    X_trans = _to_dense(preprocessor.transform(df[FEATURE_COLUMNS]))
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(X_trans)
    var_pct = [round(float(v) * 100.0, 1) for v in pca.explained_variance_ratio_]

    points = []
    id_to_coords: dict[int, tuple[float, float]] = {}
    for idx, (_, row) in enumerate(df.iterrows()):
        px = round(float(coords[idx, 0]), 4)
        py = round(float(coords[idx, 1]), 4)
        rid = int(row["ID"]) if pd.notna(row.get("ID")) else idx
        id_to_coords[rid] = (px, py)
        points.append(
            {
                "id": rid,
                "x": px,
                "y": py,
                "purchased_bike": str(row.get("Purchased Bike", "")),
                "income": None if pd.isna(row.get("Income")) else float(row["Income"]),
                "age": None if pd.isna(row.get("Age")) else float(row["Age"]),
                "region": None if pd.isna(row.get("Region")) else str(row["Region"]),
                "commute_distance": None if pd.isna(row.get("Commute Distance")) else str(row["Commute Distance"]),
            }
        )

    return {
        "pca": pca,
        "explained_variance_pct": var_pct,
        "points": points,
        "id_to_coords": id_to_coords,
    }


def project_query_point(model: Pipeline, pca: PCA, input_df: pd.DataFrame) -> tuple[float, float]:
    preprocessor = model.named_steps["preprocessor"]
    x_trans = _to_dense(preprocessor.transform(input_df[FEATURE_COLUMNS]))
    xy = pca.transform(x_trans)[0]
    return round(float(xy[0]), 4), round(float(xy[1]), 4)
