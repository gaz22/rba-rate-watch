import re
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

from mortgage_rate_watch.config import PROCESSED_DATA_DIR


ABS_CPI_LANDING_URL = (
    "https://www.abs.gov.au/statistics/economy/"
    "price-indexes-and-inflation/"
    "consumer-price-index-australia"
)

OUTPUT_PATH = PROCESSED_DATA_DIR / "abs_cpi_release_dates.csv"

HEADERS = {
    "User-Agent": "mortgage-rate-watch/0.1"
}


MONTH_MAP = {
    "mar": 3,
    "march": 3,
    "jun": 6,
    "june": 6,
    "sep": 9,
    "september": 9,
    "dec": 12,
    "december": 12,
}


def extract_reference_period(text: str):
    """
    Convert release titles such as:

    Consumer Price Index, Australia, September Quarter 2010
    Consumer Price Index, Australia Sep 1990
    Consumer Price Index, Australia, June 2026

    into a quarter-end date.
    """

    match = re.search(
        r"\b(Mar|March|Jun|June|Sep|September|Dec|December)"
        r"(?:\s+Quarter)?\s+(\d{4})\b",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None

    month_name = match.group(1).lower()
    year = int(match.group(2))
    month = MONTH_MAP[month_name]

    return pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)


def extract_release_date(page_text: str):
    """
    Handles both modern ABS pages:

        Released
        29/07/2026

    and legacy pages:

        Released at 11:30 AM (CANBERRA TIME) 27/10/2010
    """

    match = re.search(
        r"Released.{0,150}?(\d{2}/\d{2}/\d{4})",
        page_text,
        re.IGNORECASE | re.DOTALL,
    )

    if not match:
        return None

    return pd.to_datetime(
        match.group(1),
        format="%d/%m/%Y",
    )


def fetch_release_links():
    response = requests.get(
        ABS_CPI_LANDING_URL,
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    releases = []

    for link in soup.find_all("a", href=True):
        title = " ".join(link.stripped_strings)

        if "Consumer Price Index" not in title:
            continue

        reference_period = extract_reference_period(title)

        if reference_period is None:
            continue

        # Our RBA dataset begins in 1990.
        if reference_period.year < 1990:
            continue

        url = urljoin(
            ABS_CPI_LANDING_URL,
            link["href"],
        )

        releases.append(
            {
                "title": title,
                "reference_period_end": reference_period,
                "url": url,
            }
        )

    return pd.DataFrame(releases).drop_duplicates(
        subset=["reference_period_end"]
    )


def fetch_release_date(url: str):
    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True)

    return extract_release_date(text)


def build_release_dates():
    releases = fetch_release_links()

    print(f"Found {len(releases)} CPI quarterly release pages.")

    release_dates = []

    for i, row in releases.iterrows():
        release_date = fetch_release_date(row["url"])

        print(
            row["reference_period_end"].date(),
            "->",
            release_date.date() if release_date is not None else "NOT FOUND",
        )

        release_dates.append(release_date)

    releases["release_date"] = release_dates

    releases = releases.dropna(
        subset=["release_date"]
    )

    releases = releases.sort_values(
        "reference_period_end"
    ).reset_index(drop=True)

    return releases


def save_release_dates(df: pd.DataFrame):
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print()
    print(f"Saved {len(df)} release dates to:")
    print(OUTPUT_PATH)


if __name__ == "__main__":
    df = build_release_dates()

    print()
    print(df.tail(10))

    save_release_dates(df)