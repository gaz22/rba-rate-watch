from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
    PROJECT_ROOT,
)


SCHEDULE_PATH = (
    PROJECT_ROOT
    / "data"
    / "reference"
    / "rba_meeting_schedule.csv"
)


def get_next_meeting() -> dict:
    today = datetime.now(
        ZoneInfo("Australia/Sydney")
    ).date()

    schedule = pd.read_csv(
        SCHEDULE_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    upcoming = schedule[
        schedule["decision_date"].dt.date
        >= today
    ].sort_values(
        "decision_date"
    )

    if upcoming.empty:
        raise ValueError(
            "No upcoming RBA meetings "
            "are available."
        )

    decision_date = pd.Timestamp(
        upcoming.iloc[0]["decision_date"]
    )

    t7_date = (
        decision_date
        - pd.Timedelta(days=7)
    )

    t1_date = (
        decision_date
        - pd.Timedelta(days=1)
    )

    recorded_horizons = set()

    if (
        LIVE_FORECASTS_PATH.exists()
        and LIVE_FORECASTS_PATH.stat().st_size > 0
    ):
        history = pd.read_csv(
            LIVE_FORECASTS_PATH,
            parse_dates=[
                "decision_date",
            ],
        )

        if not history.empty:
            matching = history[
                history["decision_date"].dt.date
                == decision_date.date()
            ]

            recorded_horizons = set(
                matching[
                    "horizon_days"
                ].astype(int)
            )

    def status(
        horizon: int,
        forecast_date: pd.Timestamp,
    ) -> str:
        if horizon in recorded_horizons:
            return "recorded"

        if today < forecast_date.date():
            return "upcoming"

        return "due"

    return {
        "decision_date": (
            decision_date.date()
        ),
        "days_until_decision": (
            decision_date.date()
            - today
        ).days,
        "t7_forecast_date": (
            t7_date.date()
        ),
        "t1_forecast_date": (
            t1_date.date()
        ),
        "t7_status": status(
            7,
            t7_date,
        ),
        "t1_status": status(
            1,
            t1_date,
        ),
    }