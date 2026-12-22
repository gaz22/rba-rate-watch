import os
import subprocess
import sys
from pathlib import Path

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
    "mortgage_rate_watch.features.build_forecast_snapshots",
    "mortgage_rate_watch.modeling.evaluate_horizons",
    "mortgage_rate_watch.modeling.train_horizons",
]


def run_module(module: str) -> None:
    print()
    print("=" * 70)
    print(f"Running: {module}")
    print("=" * 70)

    sys.stdout.flush()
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


def refresh_history() -> None:
    """Catch up missed statements and summaries even on non-decision days."""
    from mortgage_rate_watch.analysis.backfill_historical_rationales import backfill
    from mortgage_rate_watch.ingestion import rba_decision_statements as statements

    meetings = pd.read_csv(PROCESSED_DATA_DIR / "rba_decision_dates.csv", parse_dates=["decision_date"])
    cached = statements._load_existing_statements()
    missing = set(meetings.decision_date) - set(cached.decision_date)
    if missing:
        fetched = statements.fetch_rba_decision_statements(start_year=min(missing).year)
        combined = pd.concat([cached, fetched], ignore_index=True).drop_duplicates(
            subset=["decision_date", "source_url"], keep="last"
        ).sort_values("decision_date")
        statements.save_rba_decision_statements(combined)
        if missing - set(combined.decision_date):
            print("Some statements are still unavailable. Will retry next refresh.")

    if os.getenv("GROQ_API_KEY"):
        _, _, failed = backfill(limit=2)
        if failed:
            print("Historical summaries incomplete. Will retry next refresh.")
    else:
        print("Skipping historical summaries because GROQ_API_KEY is unavailable.")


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

    if output := os.getenv("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as stream:
            print(f"retrained={str(new_rba_decision).lower()}", file=stream)

    # Optional commentary must never prevent updated rates and models being saved.
    try:
        refresh_history()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Historical analysis refresh failed. Will retry next run: {exc}", file=sys.stderr)

    print()
    print(
        "Refresh pipeline completed successfully."
    )


if __name__ == "__main__":
    main()