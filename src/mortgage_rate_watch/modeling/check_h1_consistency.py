import pandas as pd

from mortgage_rate_watch.config import PROCESSED_DATA_DIR
from mortgage_rate_watch.modeling.train import FEATURES


BASE_PATH = (
    PROCESSED_DATA_DIR / "model_dataset_v04.csv"
)

SNAPSHOT_PATH = (
    PROCESSED_DATA_DIR / "forecast_snapshots_v01.csv"
)


def main() -> None:
    base = pd.read_csv(
        BASE_PATH,
        parse_dates=["decision_date"],
    )

    snapshots = pd.read_csv(
        SNAPSHOT_PATH,
        parse_dates=["decision_date"],
    )

    h1 = snapshots[
        snapshots["horizon_days"] == 1
    ].copy()

    check = base[
        [
            "decision_date",
            "decision",
            *FEATURES,
        ]
    ].merge(
        h1[
            [
                "decision_date",
                "decision",
                *FEATURES,
            ]
        ],
        on="decision_date",
        suffixes=("_base", "_h1"),
        validate="one_to_one",
    )

    print(
        "Rows compared:",
        len(check),
    )

    print()
    print("Feature differences:")

    for feature in FEATURES:
        diff = (
            check[f"{feature}_base"]
            - check[f"{feature}_h1"]
        ).abs()

        print(
            f"{feature}: "
            f"max difference = {diff.max()}, "
            f"different rows = "
            f"{(diff > 1e-12).sum()}"
        )

    different_targets = (
        check["decision_base"]
        != check["decision_h1"]
    ).sum()

    print()
    print(
        "Different targets:",
        different_targets,
    )


if __name__ == "__main__":
    main()