from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
    PROJECT_ROOT,
)


DATASET_PATH = (
    PROCESSED_DATA_DIR / "model_dataset_v04.csv"
)

MODEL_DIR = PROJECT_ROOT / "models"

MODEL_PATH = (
    MODEL_DIR / "rate_direction_v05.joblib"
)


FEATURES = [
    "bank_bill_spread",
    "bank_bill_change_5d",
    "bank_bill_change_20d",
    "unemployment_rate_sa",
    "unemployment_change_1m",
    "unemployment_change_3m",
]


def build_model() -> Pipeline:
    return Pipeline(
        steps=[
            (
                "scaler",
                StandardScaler(),
            ),
            (
                "classifier",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )


def load_training_data() -> pd.DataFrame:
    df = pd.read_csv(
        DATASET_PATH,
        parse_dates=["decision_date"],
    )

    required_columns = [
        "decision",
        *FEATURES,
    ]

    missing = df[
        required_columns
    ].isna().sum()

    if missing.any():
        raise ValueError(
            f"Missing training data:\n"
            f"{missing[missing > 0]}"
        )

    return df


def train_model(
    df: pd.DataFrame,
) -> Pipeline:
    model = build_model()

    X = df[FEATURES]
    y = df["decision"]

    model.fit(X, y)

    return model


def save_model(
    model: Pipeline,
) -> None:
    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(
        model,
        MODEL_PATH,
    )

    print(f"Saved model to:")
    print(MODEL_PATH)


if __name__ == "__main__":
    df = load_training_data()

    model = train_model(df)

    print(
        f"Training observations: {len(df)}"
    )

    print(
        "Training period:",
        df["decision_date"].min(),
        "to",
        df["decision_date"].max(),
    )

    print(
        "Classes:",
        model.named_steps[
            "classifier"
        ].classes_,
    )

    save_model(model)