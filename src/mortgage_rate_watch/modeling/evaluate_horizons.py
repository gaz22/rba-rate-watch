import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
)

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
)
from mortgage_rate_watch.modeling.train import (
    FEATURES,
    build_model,
)


DATASET_PATH = (
    PROCESSED_DATA_DIR
    / "forecast_snapshots_v01.csv"
)

VALIDATION_YEARS = range(
    2018,
    2027,
)


def load_data() -> pd.DataFrame:
    df = pd.read_csv(
        DATASET_PATH,
        parse_dates=[
            "decision_date",
            "forecast_date",
        ],
    )

    return df.sort_values(
        [
            "horizon_days",
            "decision_date",
        ]
    ).reset_index(drop=True)


def evaluate_horizon(
    df: pd.DataFrame,
    horizon: int,
) -> tuple[pd.DataFrame, dict]:
    horizon_df = df[
        df["horizon_days"] == horizon
    ].copy()

    results = []

    for year in VALIDATION_YEARS:
        train = horizon_df[
            horizon_df[
                "decision_date"
            ].dt.year < year
        ].copy()

        test = horizon_df[
            horizon_df[
                "decision_date"
            ].dt.year == year
        ].copy()

        if test.empty:
            continue

        if train["decision"].nunique() < 3:
            continue

        model = build_model()

        model.fit(
            train[FEATURES],
            train["decision"],
        )

        predictions = model.predict(
            test[FEATURES]
        )

        result = test[
            [
                "decision_date",
                "forecast_date",
                "decision",
            ]
        ].copy()

        result["prediction"] = predictions
        result["validation_year"] = year
        result["horizon_days"] = horizon

        results.append(result)

    predictions_df = pd.concat(
        results,
        ignore_index=True,
    )

    y_true = predictions_df["decision"]
    y_pred = predictions_df["prediction"]

    cm = confusion_matrix(
        y_true,
        y_pred,
        labels=[
            "CUT",
            "HOLD",
            "HIKE",
        ],
    )

    metrics = {
        "horizon_days": horizon,
        "n": len(predictions_df),
        "accuracy": accuracy_score(
            y_true,
            y_pred,
        ),
        "balanced_accuracy":
            balanced_accuracy_score(
                y_true,
                y_pred,
            ),
        "cut_recall":
            cm[0, 0] / cm[0].sum(),
        "hold_recall":
            cm[1, 1] / cm[1].sum(),
        "hike_recall":
            cm[2, 2] / cm[2].sum(),
    }

    return predictions_df, metrics


def main() -> None:
    df = load_data()

    all_metrics = []

    for horizon in sorted(
        df["horizon_days"].unique()
    ):
        predictions, metrics = (
            evaluate_horizon(
                df,
                horizon,
            )
        )

        all_metrics.append(metrics)

        print()
        print("=" * 60)
        print(
            f"HORIZON: {horizon} DAY(S)"
        )
        print("=" * 60)

        print(
            classification_report(
                predictions["decision"],
                predictions["prediction"],
                digits=3,
                zero_division=0,
            )
        )

        print("Confusion matrix:")
        print(
            confusion_matrix(
                predictions["decision"],
                predictions["prediction"],
                labels=[
                    "CUT",
                    "HOLD",
                    "HIKE",
                ],
            )
        )

    metrics_df = pd.DataFrame(
        all_metrics
    )

    print()
    print("=" * 60)
    print("HORIZON COMPARISON")
    print("=" * 60)

    print(
        metrics_df.round(3).to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()