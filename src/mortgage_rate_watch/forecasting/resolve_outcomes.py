import pandas as pd

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
    PROCESSED_DATA_DIR,
)


RBA_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decisions.csv"
)


def resolve_outcomes() -> int:
    if not LIVE_FORECASTS_PATH.exists():
        print(
            "No live forecast history exists yet."
        )
        return 0

    if LIVE_FORECASTS_PATH.stat().st_size == 0:
        print(
            "Live forecast history is empty."
        )
        return 0

    history = pd.read_csv(
        LIVE_FORECASTS_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    if history.empty:
        print(
            "Live forecast history is empty."
        )
        return 0

def main() -> None:
    resolve_outcomes()


if __name__ == "__main__":
    main()