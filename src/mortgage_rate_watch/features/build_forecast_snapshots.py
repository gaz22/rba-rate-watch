import numpy as np
import pandas as pd

from mortgage_rate_watch.config import PROCESSED_DATA_DIR


MEETINGS_PATH = (
    PROCESSED_DATA_DIR / "model_dataset_v04.csv"
)

RBA_RATES_PATH = (
    PROCESSED_DATA_DIR / "rba_decisions.csv"
)

MARKET_PATH = (
    PROCESSED_DATA_DIR / "rba_market_rates_daily.csv"
)

LABOUR_PATH = (
    PROCESSED_DATA_DIR / "abs_labour_force_releases.csv"
)

OUTPUT_PATH = (
    PROCESSED_DATA_DIR / "forecast_snapshots_v01.csv"
)


HORIZONS = [
    1,
    7,
    14,
    30,
]


def load_meetings() -> pd.DataFrame:
    meetings = pd.read_csv(
        MEETINGS_PATH,
        parse_dates=["decision_date"],
    )

    meetings = (
        meetings[
            [
                "decision_date",
                "decision",
            ]
        ]
        .drop_duplicates(
            subset=["decision_date"]
        )
        .sort_values("decision_date")
        .reset_index(drop=True)
    )

    return meetings


def load_cash_rates() -> pd.DataFrame:
    rates = pd.read_csv(
        RBA_RATES_PATH,
        parse_dates=["effective_date"],
    )

    rates = (
        rates[
            [
                "effective_date",
                "cash_rate_target_pct",
            ]
        ]
        .rename(
            columns={
                "effective_date":
                    "cash_rate_effective_date",
                "cash_rate_target_pct":
                    "cash_rate_before_pct",
            }
        )
        .sort_values(
            "cash_rate_effective_date"
        )
        .reset_index(drop=True)
    )

    return rates


def load_market() -> pd.DataFrame:
    market = pd.read_csv(
        MARKET_PATH,
        parse_dates=["market_date"],
    )

    return (
        market
        .sort_values("market_date")
        .reset_index(drop=True)
    )


def load_labour() -> pd.DataFrame:
    labour = pd.read_csv(
        LABOUR_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    )

    labour = (
        labour
        .sort_values("release_date")
        .reset_index(drop=True)
    )

    # Calculate momentum before doing any
    # point-in-time filtering.
    labour["unemployment_change_1m"] = (
        labour["unemployment_rate_sa"].diff(1)
    )

    labour["unemployment_change_3m"] = (
        labour["unemployment_rate_sa"].diff(3)
    )

    labour = labour.rename(
        columns={
            "reference_period_end":
                "labour_reference_period_end",
            "release_date":
                "labour_release_date",
        }
    )

    return labour


def build_base_snapshots(
    meetings: pd.DataFrame,
) -> pd.DataFrame:
    snapshots = []

    for horizon in HORIZONS:
        current = meetings.copy()

        current["horizon_days"] = horizon

        current["forecast_date"] = (
            current["decision_date"]
            - pd.to_timedelta(
                horizon,
                unit="D",
            )
        )

        snapshots.append(current)

    return (
        pd.concat(
            snapshots,
            ignore_index=True,
        )
        .sort_values("forecast_date")
        .reset_index(drop=True)
    )


def attach_cash_rate(
    df: pd.DataFrame,
    rates: pd.DataFrame,
) -> pd.DataFrame:
    return pd.merge_asof(
        df.sort_values("forecast_date"),
        rates.sort_values(
            "cash_rate_effective_date"
        ),
        left_on="forecast_date",
        right_on="cash_rate_effective_date",
        direction="backward",
        allow_exact_matches=True,
    )


def attach_market(
    df: pd.DataFrame,
    market: pd.DataFrame,
) -> pd.DataFrame:
    return pd.merge_asof(
        df.sort_values("forecast_date"),
        market.sort_values("market_date"),
        left_on="forecast_date",
        right_on="market_date",
        direction="backward",
        allow_exact_matches=True,
    )


def attach_labour(
    df: pd.DataFrame,
    labour: pd.DataFrame,
) -> pd.DataFrame:
    return pd.merge_asof(
        df.sort_values("forecast_date"),
        labour.sort_values(
            "labour_release_date"
        ),
        left_on="forecast_date",
        right_on="labour_release_date",
        direction="backward",
        allow_exact_matches=True,
    )


def build_snapshots() -> pd.DataFrame:
    meetings = load_meetings()
    rates = load_cash_rates()
    market = load_market()
    labour = load_labour()

    df = build_base_snapshots(
        meetings
    )

    df = attach_cash_rate(
        df,
        rates,
    )

    df = attach_market(
        df,
        market,
    )

    df = attach_labour(
        df,
        labour,
    )

    df["bank_bill_spread"] = (
        df["bank_bill_90d_pct"]
        - df["cash_rate_before_pct"]
    )

    columns = [
        "decision_date",
        "forecast_date",
        "horizon_days",

        # Current policy
        "cash_rate_effective_date",
        "cash_rate_before_pct",

        # Market
        "market_date",
        "bank_bill_90d_pct",
        "bank_bill_spread",
        "bank_bill_change_5d",
        "bank_bill_change_20d",

        # Labour
        "labour_reference_period_end",
        "labour_release_date",
        "unemployment_rate_sa",
        "unemployment_change_1m",
        "unemployment_change_3m",

        # Target
        "decision",
    ]

    return df[columns]


def validate(
    df: pd.DataFrame,
) -> None:
    expected_rows = (
        df["decision_date"].nunique()
        * len(HORIZONS)
    )

    if len(df) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows} rows, "
            f"found {len(df)}."
        )

    duplicates = df.duplicated(
        subset=[
            "decision_date",
            "horizon_days",
        ]
    )

    if duplicates.any():
        raise ValueError(
            "Duplicate decision/horizon snapshots."
        )

    actual_horizon = (
        df["decision_date"]
        - df["forecast_date"]
    ).dt.days

    if not np.array_equal(
        actual_horizon.to_numpy(),
        df["horizon_days"].to_numpy(),
    ):
        raise ValueError(
            "Forecast horizons do not match dates."
        )

    # Forecast date must always precede
    # the decision being predicted.
    if not (
        df["forecast_date"]
        < df["decision_date"]
    ).all():
        raise ValueError(
            "Forecast-date leakage detected."
        )

    # Every feature source must have been
    # available by the forecast date.
    if not (
        df["cash_rate_effective_date"]
        <= df["forecast_date"]
    ).all():
        raise ValueError(
            "Cash-rate leakage detected."
        )

    if not (
        df["market_date"]
        <= df["forecast_date"]
    ).all():
        raise ValueError(
            "Market-data leakage detected."
        )

    if not (
        df["labour_release_date"]
        <= df["forecast_date"]
    ).all():
        raise ValueError(
            "Labour-data leakage detected."
        )

    required = [
        "cash_rate_before_pct",
        "bank_bill_spread",
        "bank_bill_change_5d",
        "bank_bill_change_20d",
        "unemployment_rate_sa",
        "unemployment_change_1m",
        "unemployment_change_3m",
        "decision",
    ]

    missing = df[required].isna().sum()

    if missing.any():
        raise ValueError(
            "Missing snapshot features:\n"
            f"{missing[missing > 0]}"
        )


def save_snapshots(
    df: pd.DataFrame,
) -> None:
    df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print(
        f"Saved {len(df)} rows to:"
    )
    print(OUTPUT_PATH)


if __name__ == "__main__":
    snapshots = build_snapshots()

    validate(snapshots)

    print(
        "Rows:",
        len(snapshots),
    )

    print()

    print("Rows by horizon:")
    print(
        snapshots[
            "horizon_days"
        ].value_counts().sort_index()
    )

    print()

    print("Missing values:")
    print(
        snapshots.isna().sum()
    )

    print()

    print("Example — May 2022 hike:")
    print(
        snapshots[
            snapshots["decision_date"]
            == "2022-05-03"
        ][
            [
                "decision_date",
                "forecast_date",
                "horizon_days",
                "bank_bill_spread",
                "bank_bill_change_20d",
                "unemployment_rate_sa",
                "decision",
            ]
        ].sort_values(
            "horizon_days"
        )
    )

    print()

    save_snapshots(snapshots)