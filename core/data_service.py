import datetime
import logging
import os
import pandas as pd

logger = logging.getLogger("bike_buyer.data")

NUMERIC_FEATURES = ["Income", "Children", "Cars", "Age"]
CATEGORICAL_FEATURES = [
    "Marital Status",
    "Gender",
    "Education",
    "Occupation",
    "Home Owner",
    "Commute Distance",
    "Region",
]
FEATURE_COLUMNS = [
    "Marital Status",
    "Gender",
    "Income",
    "Children",
    "Education",
    "Occupation",
    "Home Owner",
    "Cars",
    "Commute Distance",
    "Region",
    "Age",
]
DATASET_COLUMNS = ["ID", *FEATURE_COLUMNS, "Purchased Bike"]
HISTORY_COLUMNS = [*FEATURE_COLUMNS, "Predicted_Result", "Timestamp"]

COMMUTE_ORDER = ["0-1 Miles", "1-2 Miles", "2-5 Miles", "5-10 Miles", "10+ Miles"]

DEMO_PRESETS = {
    "likely_yes": {
        "Marital Status": "Single",
        "Gender": "Male",
        "Income": 60000,
        "Children": 0,
        "Education": "Bachelors",
        "Occupation": "Professional",
        "Home Owner": "Yes",
        "Cars": 0,
        "Commute Distance": "0-1 Miles",
        "Region": "Pacific",
        "Age": 35,
    },
    "likely_no": {
        "Marital Status": "Married",
        "Gender": "Male",
        "Income": 30000,
        "Children": 4,
        "Education": "High School",
        "Occupation": "Manual",
        "Home Owner": "No",
        "Cars": 3,
        "Commute Distance": "10+ Miles",
        "Region": "North America",
        "Age": 60,
    },
}


def file_signature(path: str) -> tuple[int, int]:
    """Return (mtime_ns, size) for cache invalidation, or (0, 0) if missing."""
    if not path or not os.path.exists(path):
        return (0, 0)
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size)


def load_dataset(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Dataset file not found: {path}")
    df = pd.read_csv(path)
    logger.info("Loaded dataset rows=%d from %s", len(df), path)
    return df


def save_dataset(df: pd.DataFrame, path: str) -> None:
    df.to_csv(path, index=False)
    logger.info("Saved dataset rows=%d to %s", len(df), path)


def add_customer_row(df: pd.DataFrame, row_dict: dict, path: str) -> pd.DataFrame:
    new_row = pd.DataFrame([{col: row_dict.get(col) for col in DATASET_COLUMNS}])
    updated = pd.concat([df, new_row], ignore_index=True)
    save_dataset(updated, path)
    logger.info("Added customer ID=%s", row_dict.get("ID"))
    return updated


def delete_customer_by_id(df: pd.DataFrame, customer_id, path: str) -> pd.DataFrame:
    updated = pd.DataFrame(df.loc[df["ID"] != customer_id]).reset_index(drop=True)
    save_dataset(updated, path)
    logger.info("Deleted customer ID=%s", customer_id)
    return updated


def load_history(path: str) -> pd.DataFrame:
    empty_cols = pd.Index(HISTORY_COLUMNS)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return pd.DataFrame(columns=empty_cols)
    try:
        hist = pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=empty_cols)
    if hist.empty:
        return pd.DataFrame(columns=empty_cols)
    if "Timestamp" in hist.columns:
        hist = hist.sort_values(by="Timestamp", ascending=False).reset_index(drop=True)
    return hist


def append_history(input_df: pd.DataFrame, prediction: str, path: str) -> None:
    record = pd.DataFrame(input_df[FEATURE_COLUMNS]).copy()
    record["Predicted_Result"] = prediction
    record["Timestamp"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    write_header = not os.path.exists(path) or os.path.getsize(path) == 0
    record.to_csv(path, mode="a", header=write_header, index=False)
    logger.info("Appended prediction=%s to history %s", prediction, path)


def clear_history(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
        logger.info("Cleared history file %s", path)
