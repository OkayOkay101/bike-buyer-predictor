# Architecture & Model Guide

Technical reference for [app.py](../app.py), based on the implemented `scikit-learn` pipeline and Streamlit interface.

## Machine Learning Pipeline

`get_model_and_data()` loads `bike_buyers.csv`, drops `ID` and `Purchased Bike` from `X`, and fits a `Pipeline` on startup:

```text
Input DataFrame (11 features)
  ├── Numeric (4): Income, Children, Cars, Age
  │     └── SimpleImputer(strategy='median') -> StandardScaler()
  └── Categorical (7): Marital Status, Gender, Education, Occupation,
                       Home Owner, Commute Distance, Region
        └── SimpleImputer(strategy='most_frequent') -> OneHotEncoder(handle_unknown='ignore')
  └── Classifier: KNeighborsClassifier(n_neighbors=18, weights='distance')
```

## Dataset & Storage Files

- **`bike_buyers.csv`**: Training dataset with 13 columns (`ID`, 11 features, and target `Purchased Bike` with values `Yes`/`No`).
- **`prediction_history.csv`**: Appended on each prediction in User Mode with the 11 input columns plus `Predicted_Result` and `Timestamp` (`%Y-%m-%d %H:%M:%S`).

## Application Modes

1. **User Mode (`🚴‍♂️ โหมดผู้ใช้ (ทำนายผล)`)**: Collects 11 inputs in a 2-column form, runs `model.predict(input_data)[0]`, and saves the result via `save_prediction_history()`.
2. **History Mode (`📜 ประวัติการทำนาย`)**: Reads `prediction_history.csv`, sorts descending by `Timestamp`, displays the table, and supports deleting `prediction_history.csv`.
3. **Admin Mode (`🔒 โหมดแอดมิน (จัดการข้อมูล)`)**:
   - **Data View**: Displays all rows from `bike_buyers.csv`.
   - **Cross-Validation**: Runs `StratifiedKFold(n_splits=cv_k, shuffle=True, random_state=42)` with `cv_k` from `2` to `10` (default `5`), reporting mean accuracy, standard deviation, and per-fold accuracy.
   - **Hyperparameter Tuning**: Runs `GridSearchCV` with `cv=5`, `scoring='accuracy'`, `n_jobs=-1` over `n_neighbors` in `range(1, 31)` and `weights` in `['uniform', 'distance']`.
   - **Add / Delete Records**: Appends a new customer row or removes an existing row by `ID`, writing directly back to `bike_buyers.csv`.

## Verified UI Screenshots (`http://localhost:8501`)

### User Mode (Prediction)
![User Mode Prediction](images/mode-user-prediction.png)

### History Mode
![History Mode](images/mode-history.png)

### Admin Mode (Stratified K-Fold Cross-Validation)
![Admin Mode Cross-Validation](images/mode-admin-cv.png)

### Admin Mode (GridSearchCV Tuning)
![Admin Mode Hyperparameter Tuning](images/mode-admin-tuning.png)
