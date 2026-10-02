import csv
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

from mortgage_rate_watch.config import (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
)


CURRENT_F1_URL = (
    "https://www.rba.gov.au/"
    "statistics/tables/csv/f1-data.csv"
)

HISTORICAL_F1_URL = (
    "https://www.rba.gov.au/"
    "statistics/tables/xls-hist/f01dhist.xls"
)

HISTORICAL_PATH = (
    RAW_DATA_DIR / "rba_f1_historical.xls"
)

OUTPUT_PATH = (
    PROCESSED_DATA_DIR / "rba_market_rates_daily.csv"
)

HEADERS = {
    "User-Agent": "mortgage-rate-watch/0.1"
}


def download_historical_file() -> Path:
    RAW_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    response = requests.get(
        HISTORICAL_F1_URL,
        headers=HEADERS,
        timeout=60,
    )

    response.raise_for_status()

    HISTORICAL_PATH.write_bytes(
        response.content
    )

    return HISTORICAL_PATH


def find_bank_bill_column(
    columns,
) -> str:
    """
    Find the 90-day / 3-month bank bill column.

    RBA naming has changed over time, so don't
    rely on one exact historical column name.
    """

    for column in columns:
        text = str(column).lower()

        is_bank_bill = (
            "bab" in text
            or "bank accepted" in text
        )

        is_90_day = (
            "90" in text
            or "3-month" in text
            or "3 month" in text
        )

        if is_bank_bill and is_90_day:
            return column

    raise ValueError(
        "Could not find 90-day bank bill column."
    )


def parse_current_f1() -> pd.DataFrame:
    response = requests.get(
        CURRENT_F1_URL,
        headers=HEADERS,
        timeout=60,
    )

    response.raise_for_status()

    text = response.content.decode(
        "utf-8-sig"
    )

    rows = list(
        csv.reader(
            StringIO(text)
        )
    )

    # RBA file structure:
    #
    # row 0: table title
    # row 1: column titles
    # ...
    # row 9: series IDs
    # row 10+: observations

    titles = rows[1]

    data = pd.DataFrame(
        rows[10:],
        columns=[
            "date",
            *titles[1:],
        ],
    )

    bank_bill_column = find_bank_bill_column(
        data.columns
    )

    result = data[
        [
            "date",
            bank_bill_column,
        ]
    ].copy()

    result.columns = [
        "market_date",
        "bank_bill_90d_pct",
    ]

    result["market_date"] = pd.to_datetime(
        result["market_date"],
        format="%d-%b-%Y",
        errors="coerce",
    )

    result["bank_bill_90d_pct"] = (
        pd.to_numeric(
            result["bank_bill_90d_pct"],
            errors="coerce",
        )
    )

    return result.dropna(
        subset=[
            "market_date",
            "bank_bill_90d_pct",
        ]
    )


def parse_historical_f1(
    path: Path,
) -> pd.DataFrame:
    raw = pd.read_excel(
        path,
        header=None,
    )

    first_column = (
        raw.iloc[:, 0]
        .astype(str)
        .str.strip()
    )

    title_rows = raw.index[
        first_column.eq("Title")
    ]

    series_rows = raw.index[
        first_column.eq("Series ID")
    ]

    if len(title_rows) == 0:
        raise ValueError(
            "Could not find Title row "
            "in historical F1."
        )

    if len(series_rows) == 0:
        raise ValueError(
            "Could not find Series ID row "
            "in historical F1."
        )

    title_row = title_rows[0]
    series_row = series_rows[0]

    titles = raw.iloc[
        title_row
    ].tolist()

    data = raw.iloc[
        series_row + 1:
    ].copy()

    data.columns = [
        "date",
        *titles[1:],
    ]

    bank_bill_column = find_bank_bill_column(
        data.columns
    )

    result = data[
        [
            "date",
            bank_bill_column,
        ]
    ].copy()

    result.columns = [
        "market_date",
        "bank_bill_90d_pct",
    ]

    result["market_date"] = pd.to_datetime(
        result["market_date"],
        errors="coerce",
    )

    result["bank_bill_90d_pct"] = (
        pd.to_numeric(
            result["bank_bill_90d_pct"],
            errors="coerce",
        )
    )

    return result.dropna(
        subset=[
            "market_date",
            "bank_bill_90d_pct",
        ]
    )


def build_market_data() -> pd.DataFrame:
    historical_path = (
        download_historical_file()
    )

    historical = parse_historical_f1(
        historical_path
    )

    current = parse_current_f1()

    market = pd.concat(
        [
            historical,
            current,
        ],
        ignore_index=True,
    )

    market = (
        market
        .drop_duplicates(
            subset=["market_date"],
            keep="last",
        )
        .sort_values("market_date")
        .reset_index(drop=True)
    )

    # We only need enough history for our model.
    market = market[
        market["market_date"]
        >= "2007-01-01"
    ].copy()

    # Market momentum.
    #
    # These are differences in percentage points,
    # not percentage changes.
    market["bank_bill_change_5d"] = (
        market["bank_bill_90d_pct"]
        .diff(5)
    )

    market["bank_bill_change_20d"] = (
        market["bank_bill_90d_pct"]
        .diff(20)
    )

    return market


def validate(
    market: pd.DataFrame,
) -> None:
    if market["market_date"].duplicated().any():
        raise ValueError(
            "Duplicate market dates detected."
        )

    if not market[
        "market_date"
    ].is_monotonic_increasing:
        raise ValueError(
            "Market dates are not sorted."
        )

    if (
        market["bank_bill_90d_pct"]
        .isna()
        .any()
    ):
        raise ValueError(
            "Missing 90-day bank bill rates."
        )


def save(
    market: pd.DataFrame,
) -> None:
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    market.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print(
        f"Saved {len(market)} market observations to:"
    )
    print(OUTPUT_PATH)


if __name__ == "__main__":
    market = build_market_data()

    validate(market)

    print()
    print(market.head())
    print()

    print(market.tail(15))
    print()

    print(
        "Date range:",
        market["market_date"].min(),
        "to",
        market["market_date"].max(),
    )

    save(market)