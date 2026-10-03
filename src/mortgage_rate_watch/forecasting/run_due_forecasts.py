from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    PROJECT_ROOT,
)
from mortgage_rate_watch.forecasting.record_forecast import (
    record_forecast,
)


SCHEDULE_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "rba_meeting_schedule.csv"
)

HORIZONS = [
    7,
    1,
]


def main() -> None:
    if not SCHEDULE_PATH.exists():
        raise FileNotFoundError(
            f"Meeting schedule not found: "
            f"{SCHEDULE_PATH}"
        )

    schedule = pd.read_csv(
        SCHEDULE_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    today = datetime.now(
        ZoneInfo("Australia/Sydney")
    ).date()

    print(
        f"Checking forecasts due on "
        f"{today}..."
    )

    forecasts_due = 0
    forecasts_recorded = 0

    for _, row in schedule.iterrows():
        decision_date = pd.Timestamp(
            row["decision_date"]
        )

        for horizon in HORIZONS:
            forecast_date = (
                decision_date
                - pd.Timedelta(
                    days=horizon
                )
            )

            if (
                forecast_date.date()
                != today
            ):
                continue

            forecasts_due += 1

            print()
            print(
                f"T-{horizon} forecast due "
                f"for RBA decision "
                f"{decision_date.date()}."
            )

            recorded = record_forecast(
                decision_date=decision_date,
                horizon=horizon,
            )

            if recorded:
                forecasts_recorded += 1

    if forecasts_due == 0:
        print(
            "No T-1 or T-7 forecasts "
            "are due today."
        )

    print()
    print(
        f"Forecasts due: "
        f"{forecasts_due}"
    )

    print(
        f"Forecasts recorded: "
        f"{forecasts_recorded}"
    )


if __name__ == "__main__":
    main()