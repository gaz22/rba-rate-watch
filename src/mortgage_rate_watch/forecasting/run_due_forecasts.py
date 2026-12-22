import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    PROJECT_ROOT,
)
from mortgage_rate_watch.forecasting.record_challenger import record_challenger
from mortgage_rate_watch.forecasting.record_forecast import (
    record_forecast,
)
from mortgage_rate_watch.forecasting.retry_missing_narratives import (
    retry_missing_narratives,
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
        ZoneInfo(
            "Australia/Sydney"
        )
    ).date()

    # ---------------------------------------------------------
    # RETRY PREVIOUSLY MISSING LLM NARRATIVES
    # ---------------------------------------------------------
    #
    # This happens before today's forecast is
    # recorded so a Groq failure today is not
    # immediately retried a second time in the
    # same workflow run.
    #
    # On the following day's scheduled run,
    # it will be retried automatically.
    # ---------------------------------------------------------

    print(
        "Checking stored forecasts for "
        "missing narratives..."
    )

    (
        narratives_missing,
        narratives_added,
    ) = retry_missing_narratives()

    print()
    print(
        f"Checking forecasts due on "
        f"{today}..."
    )

    forecasts_due = 0
    forecasts_recorded = 0

    for _, row in (
        schedule.iterrows()
    ):
        decision_date = pd.Timestamp(
            row[
                "decision_date"
            ]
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

            recorded = (
                record_forecast(
                    decision_date=(
                        decision_date
                    ),
                    horizon=horizon,
                )
            )

            if recorded:
                forecasts_recorded += 1

            # Retry on the same day even if the champion already exists.
            try:
                if record_challenger(decision_date, horizon):
                    print(f"Recorded CatBoost shadow forecast for T-{horizon}.")
            except Exception as exc:  # noqa: BLE001 - optional model must not block live publication
                warnings.warn(f"Challenger skipped for T-{horizon}: {exc}", stacklevel=1)

    if forecasts_due == 0:
        print(
            "No T-1 or T-7 forecasts "
            "are due today."
        )

    print()
    print(
        "Run summary"
    )

    print(
        "-----------"
    )

    print(
        f"Narratives missing: "
        f"{narratives_missing}"
    )

    print(
        f"Narratives recovered: "
        f"{narratives_added}"
    )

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