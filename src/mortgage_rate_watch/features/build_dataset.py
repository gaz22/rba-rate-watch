import pandas as pd
import numpy as np
from mortgage_rate_watch.config import PROCESSED_DATA_DIR


RBA_OUTCOMES_PATH = PROCESSED_DATA_DIR / "rba_decisions.csv"
RBA_DATES_PATH = PROCESSED_DATA_DIR / "rba_decision_dates.csv"

CPI_VALUES_PATH = PROCESSED_DATA_DIR / "abs_cpi_quarterly.csv"
CPI_RELEASES_PATH = PROCESSED_DATA_DIR / "abs_cpi_release_dates.csv"

# OUTPUT_PATH = PROCESSED_DATA_DIR / "model_dataset_v03.csv"

LABOUR_PATH = (
    PROCESSED_DATA_DIR / "abs_labour_force_releases.csv"
)


MARKET_PATH = (
    PROCESSED_DATA_DIR
    / "rba_market_rates_daily.csv"
)

OUTPUT_PATH = (
    PROCESSED_DATA_DIR
    / "model_dataset_v04.csv"
)

def attach_latest_available_market(
    df: pd.DataFrame,
    market: pd.DataFrame,
) -> pd.DataFrame:
    df = df.sort_values("decision_date")
    market = market.sort_values("market_date")

    result = pd.merge_asof(
        df,
        market,
        left_on="decision_date",
        right_on="market_date",
        direction="backward",
        allow_exact_matches=False,
    )

    result["market_age_days"] = (
        result["decision_date"]
        - result["market_date"]
    ).dt.days

    result["bank_bill_spread"] = (
        result["bank_bill_90d_pct"]
        - result["cash_rate_before_pct"]
    )
    
    result["bank_bill_spread_abs"] = (
        result["bank_bill_spread"].abs()
    )

    result["hike_pressure"] = (
        result["bank_bill_spread"].clip(lower=0)
    )

    result["cut_pressure"] = (
        (-result["bank_bill_spread"]).clip(lower=0)
    )

    if result["bank_bill_90d_pct"].isna().any():
        bad = result[
            result["bank_bill_90d_pct"].isna()
        ]

        raise ValueError(
            f"Missing market data after point-in-time join:\n{bad}"
        )

    if not (
        result["market_date"]
        < result["decision_date"]
    ).all():
        raise ValueError(
            "Market data leakage detected."
        )

    return result

def load_market_data() -> pd.DataFrame:
    market = pd.read_csv(
        MARKET_PATH,
        parse_dates=["market_date"],
    )

    market = (
        market
        .sort_values("market_date")
        .reset_index(drop=True)
    )

    return market

def load_labour_data() -> pd.DataFrame:
    labour = pd.read_csv(
        LABOUR_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    )

    labour = labour.sort_values(
        "release_date"
    ).reset_index(drop=True)

    # Labour-market momentum
    labour["unemployment_change_1m"] = (
        labour["unemployment_rate_sa"].diff(1)
    )

    labour["unemployment_change_3m"] = (
        labour["unemployment_rate_sa"].diff(3)
    )

    return labour[
        [
            "reference_period_end",
            "release_date",
            "unemployment_rate_sa",
            "unemployment_change_1m",
            "unemployment_change_3m",
        ]
    ]
def attach_latest_available_labour(
    df: pd.DataFrame,
    labour: pd.DataFrame,
) -> pd.DataFrame:
    df = df.sort_values("decision_date")
    labour = labour.sort_values("release_date")

    # Rename so CPI and labour dates don't clash.
    labour = labour.rename(
        columns={
            "reference_period_end":
                "labour_reference_period_end",
            "release_date":
                "labour_release_date",
        }
    )

    result = pd.merge_asof(
        df,
        labour,
        left_on="decision_date",
        right_on="labour_release_date",
        direction="backward",
        allow_exact_matches=False,
    )

    result["labour_age_days"] = (
        result["decision_date"]
        - result["labour_release_date"]
    ).dt.days

    if result["unemployment_rate_sa"].isna().any():
        bad = result[
            result["unemployment_rate_sa"].isna()
        ]

        raise ValueError(
            f"Missing labour data after point-in-time join:\n{bad}"
        )

    if not (
        result["labour_release_date"]
        < result["decision_date"]
    ).all():
        raise ValueError(
        "Labour data leakage detected."
    )

    return result

def load_rba_data() -> pd.DataFrame:
    outcomes = pd.read_csv(
        RBA_OUTCOMES_PATH,
        parse_dates=["effective_date"],
    ).sort_values("effective_date")

    dates = pd.read_csv(
        RBA_DATES_PATH,
        parse_dates=["decision_date"],
    ).sort_values("decision_date")

    model_outcomes = outcomes[
        outcomes["effective_date"] >= "2008-01-01"
    ].copy()

    # First: attach the outcome of each RBA meeting.
    df = pd.merge_asof(
        dates,
        model_outcomes,
        left_on="decision_date",
        right_on="effective_date",
        direction="forward",
        tolerance=pd.Timedelta(days=7),
    )

    if df["decision"].isna().any():
        unmatched = df[df["decision"].isna()]
        raise ValueError(
            f"Unmatched RBA decisions:\n{unmatched}"
        )

    df["effective_gap_days"] = (
        df["effective_date"]
        - df["decision_date"]
    ).dt.days

    # Second: find the cash rate that was ALREADY in effect
    # before the Board decision.
    historical_rates = (
        outcomes[
            [
                "effective_date",
                "cash_rate_target_pct",
            ]
        ]
        .rename(
            columns={
                "effective_date": "previous_rate_effective_date",
                "cash_rate_target_pct": "cash_rate_before_pct",
            }
        )
        .sort_values("previous_rate_effective_date")
    )

    df = pd.merge_asof(
        df.sort_values("decision_date"),
        historical_rates,
        left_on="decision_date",
        right_on="previous_rate_effective_date",
        direction="backward",
    )

    # Sanity check:
    # previous rate + decision change must equal new rate.
    expected_target = (
        df["cash_rate_before_pct"]
        + df["change_pct_points"]
    )

    if not np.allclose(
        expected_target,
        df["cash_rate_target_pct"],
    ):
        raise ValueError(
            "Cash-rate history does not reconcile with decision changes."
        )

    df["previous_decision"] = df["decision"].shift(1)

    return df

def load_cpi_data() -> pd.DataFrame:
    values = pd.read_csv(
        CPI_VALUES_PATH,
        parse_dates=["reference_period_end"],
    )

    releases = pd.read_csv(
        CPI_RELEASES_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    )

    cpi = values.merge(
        releases[
            [
                "reference_period_end",
                "release_date",
            ]
        ],
        on="reference_period_end",
        how="inner",
        validate="one_to_one",
    )

    cpi = cpi.sort_values(
        "release_date"
    ).reset_index(drop=True)

    # Inflation momentum features
    cpi["cpi_yoy_change_1q"] = (
        cpi["cpi_yoy_pct"].diff(1)
    )

    cpi["cpi_yoy_change_2q"] = (
        cpi["cpi_yoy_pct"].diff(2)
    )

    cpi["cpi_qoq_change_1q"] = (
        cpi["cpi_qoq_pct"].diff(1)
    )

    return cpi
def attach_latest_available_cpi(
    rba: pd.DataFrame,
    cpi: pd.DataFrame,
) -> pd.DataFrame:
    rba = rba.sort_values("decision_date")
    cpi = cpi.sort_values("release_date")

    df = pd.merge_asof(
        rba,
        cpi,
        left_on="decision_date",
        right_on="release_date",
        direction="backward",
        allow_exact_matches=False,
    )

    df["cpi_age_days"] = (
        df["decision_date"]
        - df["release_date"]
    ).dt.days

    if df["cpi_yoy_pct"].isna().any():
        bad = df[
            df["cpi_yoy_pct"].isna()
        ]

        raise ValueError(
            f"Missing CPI data after point-in-time join:\n{bad}"
        )

    if not (
        df["release_date"]
        < df["decision_date"]
    ).all():
        raise ValueError(
            "CPI data leakage detected."
        )

    return df


def build_dataset() -> pd.DataFrame:
    rba = load_rba_data()
    cpi = load_cpi_data()
    labour = load_labour_data()
    market = load_market_data()

    df = attach_latest_available_cpi(
        rba,
        cpi,
    )

    df = attach_latest_available_labour(
        df,
        labour,
    )

    df = attach_latest_available_market(
        df,
        market,
    )

    df["real_rate_proxy"] = (
        df["cash_rate_before_pct"]
        - df["cpi_yoy_pct"]
    )

    columns = [
        # RBA
        "decision_date",
        "effective_date",
        "effective_gap_days",
        "cash_rate_before_pct",
        "previous_decision",

        # CPI
        "reference_period_end",
        "release_date",
        "cpi_index",
        "cpi_qoq_pct",
        "cpi_yoy_pct",
        "cpi_yoy_change_1q",
        "cpi_yoy_change_2q",
        "cpi_qoq_change_1q",
        "real_rate_proxy",
        "cpi_age_days",

        # Labour market
        "labour_reference_period_end",
        "labour_release_date",
        "unemployment_rate_sa",
        "unemployment_change_1m",
        "unemployment_change_3m",
        "labour_age_days",

        # Market expectations
        "market_date",
        "bank_bill_90d_pct",
        "bank_bill_change_5d",
        "bank_bill_change_20d",
        "bank_bill_spread",
        "market_age_days",
        "bank_bill_spread_abs",
        "hike_pressure",
        "cut_pressure",

        # Target
        "decision",
    ]

    return df[columns]


def save_dataset(df: pd.DataFrame) -> None:
    df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print(f"Saved {len(df)} rows to:")
    print(OUTPUT_PATH)


if __name__ == "__main__":
    dataset = build_dataset()

    print(dataset.tail(15))
    print()

    print("Target distribution:")
    print(dataset["decision"].value_counts())
    print()

    print("Effective-date gap:")
    print(
        dataset["effective_gap_days"]
        .value_counts()
        .sort_index()
    )
    print()

    print("Missing values:")
    print(dataset.isna().sum())
    print()

    save_dataset(dataset)