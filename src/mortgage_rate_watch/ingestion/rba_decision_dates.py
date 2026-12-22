import re

import pandas as pd
import requests
from bs4 import BeautifulSoup

from mortgage_rate_watch.config import PROCESSED_DATA_DIR

START_YEAR = 2008


BASE_URL = (
    "https://www.rba.gov.au/"
    "monetary-policy/int-rate-decisions/{year}/"
)

OUTPUT_PATH = (
    PROCESSED_DATA_DIR / "rba_decision_dates.csv"
)

HEADERS = {
    "User-Agent": "mortgage-rate-watch/0.1"
}


DATE_PATTERN = re.compile(
    r"^\d{1,2}\s+"
    r"(January|February|March|April|May|June|"
    r"July|August|September|October|November|December)"
    r"\s+\d{4}$"
)


def fetch_decision_dates_for_year(year: int) -> pd.DataFrame:
    url = BASE_URL.format(year=year)
    if year == pd.Timestamp.now(tz="Australia/Sydney").year:
        url = BASE_URL.split("{year}")[0]

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30,
    )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    dates = []

    for link in soup.find_all("a", href=True):
        text = " ".join(link.stripped_strings)
        href = link["href"]

        # Only accept monetary-policy media releases
        # belonging to the requested year.
        expected_path = f"/media-releases/{year}/"

        if expected_path not in href:
            continue

        if not DATE_PATTERN.match(text):
            continue

        decision_date = pd.to_datetime(
            text,
            format="%d %B %Y",
        )

        dates.append(
            {
                "decision_date": decision_date,
                "year": year,
            }
        )

    return (
        pd.DataFrame(dates, columns=["decision_date", "year"])
        .drop_duplicates(subset=["decision_date"])
        .sort_values("decision_date")
        .reset_index(drop=True)
    )

def fetch_all_decision_dates() -> pd.DataFrame:
    frames = []

    for year in range(
        START_YEAR,
        pd.Timestamp.now(tz="Australia/Sydney").year + 1,
    ):
        df = fetch_decision_dates_for_year(year)

        print(
            f"{year}: {len(df)} decisions"
        )

        if not df.empty:
            frames.append(df)

    result = pd.concat(
        frames,
        ignore_index=True,
    )

    result = result.sort_values(
        "decision_date"
    ).reset_index(drop=True)

    if result["decision_date"].duplicated().any():
        raise ValueError("Duplicate RBA decision dates found.")

    if not (result["decision_date"].dt.year == result["year"]).all():
        raise ValueError("Decision year does not match page year.")

    return result


def save_decision_dates(df: pd.DataFrame) -> None:
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print()
    print(f"Saved {len(df)} RBA decision dates to:")
    print(OUTPUT_PATH)


if __name__ == "__main__":
    decisions = fetch_all_decision_dates()

    print()
    print(decisions.tail(15))

    save_decision_dates(decisions)