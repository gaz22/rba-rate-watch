from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
)
from mortgage_rate_watch.modeling.predict import (
    predict_meeting,
)


FORECAST_HISTORY_PATH = (
    LIVE_FORECASTS_PATH
    / "data"
    / "forecasts"
    / "live_forecasts.csv"
)

HISTORY_COLUMNS = [
    "decision_date",
    "forecast_date",
    "horizon_days",
    "recorded_at",
    "prediction",
    "p_cut",
    "p_hold",
    "p_hike",
    "cash_rate",
    "market_date",
    "bank_bill_90d_pct",
    "labour_release_date",
    "labour_reference_period",
    "actual",
]


def load_history() -> pd.DataFrame:
    if not FORECAST_HISTORY_PATH.exists():
        return pd.DataFrame(
            columns=HISTORY_COLUMNS
        )

    return pd.read_csv(
        FORECAST_HISTORY_PATH,
        parse_dates=[
            "decision_date",
            "forecast_date",
            "recorded_at",
            "market_date",
            "labour_release_date",
            "labour_reference_period",
        ],
    )


def record_forecast(
    decision_date: pd.Timestamp,
    horizon: int,
) -> bool:
    forecast_date = (
        decision_date
        - pd.Timedelta(days=horizon)
    )

    today = pd.Timestamp.now(
        tz="Australia/Sydney"
    ).date()

    # Critical rule:
    # only record a forecast on its actual
    # forecast date.
    if forecast_date.date() != today:
        print(
            f"Skipping T-{horizon} forecast for "
            f"{decision_date.date()}: "
            f"forecast date is "
            f"{forecast_date.date()}, "
            f"today is {today}."
        )
        return False

    history = load_history()

    if not history.empty:
        existing = (
            (
                history["decision_date"]
                .dt.date
                == decision_date.date()
            )
            & (
                history["horizon_days"]
                == horizon
            )
        )

        if existing.any():
            print(
                f"T-{horizon} forecast for "
                f"{decision_date.date()} "
                f"already recorded."
            )
            return False

    forecast = predict_meeting(
        decision_date=decision_date,
        horizon=horizon,
    )

    row = forecast.iloc[0]
    
    market_date = pd.Timestamp(
        row["market_date"]
    ).date()

    labour_release_date = pd.Timestamp(
        row["labour_release_date"]
    ).date()

    forecast_day = (
        forecast_date.date()
    )

    market_age_days = (
        forecast_day
        - market_date
    ).days

    labour_age_days = (
        forecast_day
        - labour_release_date
    ).days

    if market_age_days > 7:
        print(
            "Forecast not recorded: "
            "market data is stale "
            f"({market_age_days} days old)."
        )
        return False

    if labour_age_days > 45:
        print(
            "Forecast not recorded: "
            "labour data is stale "
            f"({labour_age_days} days old)."
        )
        return False

    recorded_at = datetime.now(
        ZoneInfo("Australia/Sydney")
    )

    new_record = pd.DataFrame(
        [
            {
                "decision_date":
                    row["decision_date"],
                "forecast_date":
                    row["forecast_date"],
                "horizon_days":
                    row["horizon_days"],
                "recorded_at":
                    recorded_at.isoformat(),
                "prediction":
                    row["prediction"],
                "p_cut":
                    row["p_cut"],
                "p_hold":
                    row["p_hold"],
                "p_hike":
                    row["p_hike"],
                "cash_rate":
                    row["cash_rate"],
                "market_date":
                    row["market_date"],
                "bank_bill_90d_pct":
                    row[
                        "bank_bill_90d_pct"
                    ],
                "labour_release_date":
                    row[
                        "labour_release_date"
                    ],
                "labour_reference_period":
                    row[
                        "labour_reference_period"
                    ],
                "actual":
                    "PENDING",
            }
        ]
    )

    FORECAST_HISTORY_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    updated = pd.concat(
        [
            history,
            new_record,
        ],
        ignore_index=True,
    )

    updated.to_csv(
        FORECAST_HISTORY_PATH,
        index=False,
    )

    print()
    print(
        f"Recorded genuine live T-{horizon} "
        f"forecast for "
        f"{decision_date.date()}."
    )

    print(
        f"Prediction: "
        f"{row['prediction']}"
    )

    print(
        f"CUT={row['p_cut']:.1%}, "
        f"HOLD={row['p_hold']:.1%}, "
        f"HIKE={row['p_hike']:.1%}"
    )

    return True


def main() -> None:
    parser = ArgumentParser()

    parser.add_argument(
        "--decision-date",
        required=True,
        help=(
            "RBA decision date in "
            "YYYY-MM-DD format."
        ),
    )

    parser.add_argument(
        "--horizon",
        required=True,
        type=int,
        choices=[1, 7],
    )

    args = parser.parse_args()

    record_forecast(
        decision_date=pd.Timestamp(
            args.decision_date
        ),
        horizon=args.horizon,
    )


if __name__ == "__main__":
    main()