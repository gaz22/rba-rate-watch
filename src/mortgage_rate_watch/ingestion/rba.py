from io import StringIO

import pandas as pd
import requests

from mortgage_rate_watch.config import PROCESSED_DATA_DIR


RBA_CASH_RATE_URL = "https://www.rba.gov.au/statistics/cash-rate/"


def classify_decision(change: float) -> str:
    if change > 0:
        return "HIKE"
    if change < 0:
        return "CUT"
    return "HOLD"


def fetch_rba_decisions() -> pd.DataFrame:
    response = requests.get(
        RBA_CASH_RATE_URL,
        timeout=30,
        headers={"User-Agent": "mortgage-rate-watch/0.1"},
    )
    response.raise_for_status()

    tables = pd.read_html(StringIO(response.text))

    if not tables:
        raise RuntimeError("No tables found on RBA cash-rate page.")

    df = tables[0].iloc[:, :3].copy()

    df.columns = [
        "effective_date",
        "change_pct_points",
        "cash_rate_target_pct",
    ]

    df["effective_date"] = pd.to_datetime(
        df["effective_date"],
        errors="coerce",
    )

    df["change_pct_points"] = pd.to_numeric(
        df["change_pct_points"]
        .astype(str)
        .str.replace("+", "", regex=False)
        .str.replace("−", "-", regex=False),
        errors="coerce",
    )

    df["cash_rate_target_pct"] = pd.to_numeric(
        df["cash_rate_target_pct"],
        errors="coerce",
    )

    df = df.dropna(
        subset=[
            "effective_date",
            "change_pct_points",
            "cash_rate_target_pct",
        ]
    )

    df["decision"] = df["change_pct_points"].apply(classify_decision)

    df = df.sort_values("effective_date").reset_index(drop=True)

    return df


def save_rba_decisions(df: pd.DataFrame) -> None:
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

    output_path = PROCESSED_DATA_DIR / "rba_decisions.csv"
    df.to_csv(output_path, index=False)

    print(f"Saved {len(df)} rows to {output_path}")


if __name__ == "__main__":
    decisions = fetch_rba_decisions()

    print(decisions.tail(10))
    print()
    print(decisions["decision"].value_counts())

    save_rba_decisions(decisions)