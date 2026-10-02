from pathlib import Path

import pandas as pd
import requests

from mortgage_rate_watch.config import RAW_DATA_DIR, PROCESSED_DATA_DIR


ABS_CPI_URL = (
    "https://www.abs.gov.au/statistics/economy/"
    "price-indexes-and-inflation/"
    "consumer-price-index-australia/"
    "jun-2026/6401017.xlsx"
)

RAW_CPI_PATH = RAW_DATA_DIR / "abs_cpi_quarterly.xlsx"
PROCESSED_CPI_PATH = PROCESSED_DATA_DIR / "abs_cpi_quarterly.csv"


def download_cpi_file() -> Path:
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    response = requests.get(
        ABS_CPI_URL,
        timeout=30,
        headers={"User-Agent": "mortgage-rate-watch/0.1"},
    )

    response.raise_for_status()

    RAW_CPI_PATH.write_bytes(response.content)

    print(f"Downloaded CPI data to {RAW_CPI_PATH}")

    return RAW_CPI_PATH


def parse_cpi_file(path: Path) -> pd.DataFrame:
    raw = pd.read_excel(
        path,
        sheet_name="Data1",
        header=None,
    )

    # ABS Table 17:
    # column 0 = reference period
    # column 9 = All Groups CPI, Australia
    df = raw.iloc[10:, [0, 9]].copy()

    df.columns = [
        "reference_date",
        "cpi_index",
    ]

    df["reference_date"] = pd.to_datetime(
        df["reference_date"],
        errors="coerce",
    )

    df["cpi_index"] = pd.to_numeric(
        df["cpi_index"],
        errors="coerce",
    )

    df = df.dropna(
        subset=["reference_date", "cpi_index"]
    )

    df = df.sort_values("reference_date").reset_index(drop=True)

    # Convert ABS reference month such as 2026-06-01
    # into the actual quarter-end date.
    df["reference_period_end"] = (
        df["reference_date"] + pd.offsets.MonthEnd(0)
    )

    # Quarter-on-quarter inflation
    df["cpi_qoq_pct"] = (
        df["cpi_index"]
        .pct_change()
        .mul(100)
    )

    # Year-on-year inflation
    df["cpi_yoy_pct"] = (
        df["cpi_index"]
        .pct_change(4)
        .mul(100)
    )

    return df[
        [
            "reference_period_end",
            "cpi_index",
            "cpi_qoq_pct",
            "cpi_yoy_pct",
        ]
    ]


def save_cpi_data(df: pd.DataFrame) -> None:
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        PROCESSED_CPI_PATH,
        index=False,
    )

    print(f"Saved {len(df)} CPI observations to:")
    print(PROCESSED_CPI_PATH)


if __name__ == "__main__":
    path = download_cpi_file()

    cpi = parse_cpi_file(path)

    print(cpi.tail(10))

    save_cpi_data(cpi)