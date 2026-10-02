import subprocess
import sys


STEPS = [
    "mortgage_rate_watch.ingestion.rba",
    "mortgage_rate_watch.ingestion.rba_decision_dates",
    "mortgage_rate_watch.ingestion.rba_market_rates",
    "mortgage_rate_watch.ingestion.abs_labour_force",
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


def main() -> None:
    for module in STEPS:
        run_module(module)

    print()
    print("Refresh pipeline completed successfully.")


if __name__ == "__main__":
    main()