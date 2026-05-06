"""
Train the placement prediction model using the real placement dataset.

How to run:
    python3 train_model.py

Expected CSV:
    data/placement_data.csv
"""

from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


DATA_PATH = Path("data/placement_data.csv")
MODEL_PATH = Path("models/placement_model.pkl")

POSSIBLE_TARGET_COLUMNS = [
    "placed",
    "placement",
    "placement_status",
    "placementstatus",
    "status",
    "is_placed",
]


def clean_column_names(data: pd.DataFrame) -> pd.DataFrame:
    """Make column names simple and Python-friendly."""
    data = data.copy()
    data.columns = (
        data.columns.str.strip()
        .str.lower()
        .str.replace(r"[^a-z0-9]+", "_", regex=True)
        .str.strip("_")
    )
    return data


def load_dataset(csv_path: Path) -> pd.DataFrame:
    """Load the CSV dataset from disk."""
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {csv_path}. Put your CSV inside the data folder."
        )

    data = pd.read_csv(csv_path)
    return clean_column_names(data)


def find_target_column(data: pd.DataFrame) -> str:
    """Find the placement result column."""
    for column in POSSIBLE_TARGET_COLUMNS:
        if column in data.columns:
            return column

    raise ValueError(
        "Could not find the target column. Expected one of: "
        + ", ".join(POSSIBLE_TARGET_COLUMNS)
    )


def clean_target_column(target: pd.Series) -> pd.Series:
    """Convert placement labels into 0 and 1."""
    if target.dtype == "object":
        target = target.astype(str).str.strip().str.lower()
        target = target.map(
            {
                "yes": 1,
                "y": 1,
                "placed": 1,
                "1": 1,
                "true": 1,
                "no": 0,
                "n": 0,
                "not placed": 0,
                "notplaced": 0,
                "0": 0,
                "false": 0,
            }
        )

    return target


def build_model(numeric_columns: list[str], categorical_columns: list[str]) -> Pipeline:
    """Create preprocessing steps and Random Forest model."""
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, numeric_columns),
            ("categorical", categorical_pipeline, categorical_columns),
        ]
    )

    model = RandomForestClassifier(
        n_estimators=200,
        random_state=42,
        class_weight="balanced",
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("model", model),
        ]
    )


def main() -> None:
    """Train and save the placement prediction model."""
    print("Loading dataset...")
    data = load_dataset(DATA_PATH)

    print("Cleaning dataset...")
    data = data.drop_duplicates()
    target_column = find_target_column(data)

    y = clean_target_column(data[target_column])
    x = data.drop(columns=[target_column])

    if "studentid" in x.columns:
        x = x.drop(columns=["studentid"])

    valid_rows = y.notna()
    x = x.loc[valid_rows]
    y = y.loc[valid_rows].astype(int)

    numeric_columns = x.select_dtypes(include=["int64", "float64"]).columns.tolist()
    categorical_columns = x.select_dtypes(include=["object", "bool"]).columns.tolist()

    print("Feature columns:", x.columns.tolist())
    print("Target column:", target_column)

    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.2,
        random_state=42,
        stratify=y,
    )

    print("Training Random Forest model...")
    model = build_model(numeric_columns, categorical_columns)
    model.fit(x_train, y_train)

    print("Evaluating model...")
    predictions = model.predict(x_test)
    accuracy = accuracy_score(y_test, predictions)

    print(f"Accuracy: {accuracy:.2f}")
    print("\nClassification Report:")
    print(classification_report(y_test, predictions))

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    print(f"\nModel saved successfully at: {MODEL_PATH}")


if __name__ == "__main__":
    main()
