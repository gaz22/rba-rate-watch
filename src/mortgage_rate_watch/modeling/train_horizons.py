import joblib
import pandas as pd

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
    PROJECT_ROOT,
)
from mortgage_rate_watch.modeling.train import (
    FEATURES,
    build_model,
)


DATASET_PATH = (
    PROCESSED_DATA_DIR
    / "forecast_snapshots_v01.csv"
)

MODEL_DIR = PROJECT_ROOT / "models"

SUPPORTED_HORIZONS = [
    1,
    7,
]


def load_data() -> pd.DataFrame:
    return pd.read_csv(
        DATASET_PATH,
        parse_dates=[
            "decision_date",
            "forecast_date",
        ],
    )


def train_horizon_model(
    df: pd.DataFrame,
    horizon: int,
):
    horizon_df = df[
        df["horizon_days"] == horizon
    ].copy()

    if horizon_df.empty:
        raise ValueError(
            f"No data for horizon {horizon}."
        )

    missing = horizon_df[
        [
            "decision",
            *FEATURES,
        ]
    ].isna().sum()

    if missing.any():
        raise ValueError(
            f"Missing training data:\n"
            f"{missing[missing > 0]}"
        )

    model = build_model()

    model.fit(
        horizon_df[FEATURES],
        horizon_df["decision"],
    )

    return model, horizon_df


def save_horizon_model(
    model,
    horizon: int,
) -> None:
    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    model_path = (
        MODEL_DIR
        / f"rate_direction_v05_h{horizon}.joblib"
    )

    joblib.dump(
        model,
        model_path,
    )

    print(f"Saved: {model_path}")


def main() -> None:
    df = load_data()

    for horizon in SUPPORTED_HORIZONS:
        model, training_data = (
            train_horizon_model(
                df,
                horizon,
            )
        )

        print()
        print(
            f"Horizon: T-{horizon}"
        )
        print(
            "Training observations:",
            len(training_data),
        )
        print(
            "Training period:",
            training_data["decision_date"].min(),
            "to",
            training_data["decision_date"].max(),
        )
        print(
            "Classes:",
            model.named_steps[
                "classifier"
            ].classes_,
        )

        save_horizon_model(
            model,
            horizon,
        )


if __name__ == "__main__":
    main()