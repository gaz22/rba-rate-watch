from pathlib import Path
import subprocess
import sys

import pandas as pd

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
)


RBA_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decisions.csv"
)


DATA_REFRESH_STEPS = [
    "mortgage_rate_watch.ingestion.rba",
    "mortgage_rate_watch.ingestion.rba_decision_dates",
    "mortgage_rate_watch.ingestion.rba_market_rates",
    "mortgage_rate_watch.ingestion.abs_labour_force",
]


RETRAIN_STEPS = [
    "mortgage_rate_watch.features.build_dataset",
    "mortgage_rate_watch.features.build_forecast_snapshots",
    "mortgage_rate_watch.modeling.evaluate_horizons",
    "mortgage_rate_watch.modeling.train_horizons",
]


def run_module(module: str) -> None:
    print()
    print("=" * 70)
    print(f"Running: {module}")
    print("=" * 70)

    subprocess.run(
        [
            sys.executable,
            "-m",
            module,
        ],
        check=True,
    )


def latest_rba_effective_date(
    path: Path,
) -> pd.Timestamp | None:
    if not path.exists():
        return None

    data = pd.read_csv(
        path,
        parse_dates=[
            "effective_date",
        ],
    )

    if data.empty:
        return None

    return data[
        "effective_date"
    ].max()


def main() -> None:
    before = latest_rba_effective_date(
        RBA_PATH
    )

    print(
        "Latest RBA decision before refresh:",
        before,
    )

    # Always refresh live data.
    for module in DATA_REFRESH_STEPS:
        run_module(module)

    # Resolve any genuine live forecasts whose
    # RBA outcome is now known.
    run_module(
        "mortgage_rate_watch.forecasting.resolve_outcomes"
    )

    after = latest_rba_effective_date(
        RBA_PATH
    )

    print()
    print(
        "Latest RBA decision after refresh:",
        after,
    )

    new_rba_decision = (
        before is None
        or after is None
        or after > before
    )

    if new_rba_decision:
        print()
        print(
            "New RBA decision detected."
        )
        print(
            "Rebuilding datasets and "
            "retraining models."
        )

        for module in RETRAIN_STEPS:
            run_module(module)

    else:
        print()
        print(
            "No new RBA decision detected."
        )
        print(
            "Skipping model retraining."
        )

    print()
    print(
        "Refresh pipeline completed successfully."
    )


if __name__ == "__main__":
    main()