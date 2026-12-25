import re
import time
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

from mortgage_rate_watch.config import PROCESSED_DATA_DIR

ABS_LABOUR_FORCE_URL = (
    "https://www.abs.gov.au/statistics/labour/"
    "employment-and-unemployment/"
    "labour-force-australia"
)

OUTPUT_PATH = (
    PROCESSED_DATA_DIR / "abs_labour_force_releases.csv"
)

HEADERS = {
    "User-Agent": "mortgage-rate-watch/0.1"
}


MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


REFERENCE_PATTERN = re.compile(
    r"\b("
    r"Jan(?:uary)?|"
    r"Feb(?:ruary)?|"
    r"Mar(?:ch)?|"
    r"Apr(?:il)?|"
    r"May|"
    r"Jun(?:e)?|"
    r"Jul(?:y)?|"
    r"Aug(?:ust)?|"
    r"Sep(?:t(?:ember)?)?|"
    r"Oct(?:ober)?|"
    r"Nov(?:ember)?|"
    r"Dec(?:ember)?"
    r")\s+(\d{4})\b",
    re.IGNORECASE,
)


def extract_reference_period(title: str):
    match = REFERENCE_PATTERN.search(title)

    if not match:
        return None

    month_text = match.group(1).lower()
    year = int(match.group(2))

    month = MONTHS[month_text]

    return (
        pd.Timestamp(
            year=year,
            month=month,
            day=1,
        )
        + pd.offsets.MonthEnd(0)
    )


def extract_release_date(text: str):
    match = re.search(
        r"Released.{0,150}?"
        r"(\d{1,2}/\d{1,2}/\d{4})",
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if not match:
        return None

    return pd.to_datetime(
        match.group(1),
        dayfirst=True,
    )


def extract_unemployment_rate(text: str):
    # Modern ABS pages.
    modern = re.search(
        r"In seasonally adjusted terms"
        r".{0,1000}?"
        r"unemployment rate"
        r".{0,80}?"
        r"(\d+(?:\.\d+)?)%",
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if modern:
        return float(modern.group(1))

    # Older archived ABS pages.
    archive = re.search(
        r"SEASONALLY ADJUSTED ESTIMATES"
        r".{0,2500}?"
        r"UNEMPLOYMENT RATE"
        r".{0,500}?"
        r"(?:at|to)\s+"
        r"(\d+(?:\.\d+)?)%",
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if archive:
        return float(archive.group(1))

    return None


def is_transient(error: requests.RequestException) -> bool:
    if isinstance(error, requests.HTTPError):
        return error.response is not None and error.response.status_code in {
            408, 429, 500, 502, 503, 504
        }
    return isinstance(error, (requests.Timeout, requests.ConnectionError)) and not isinstance(
        error, requests.exceptions.SSLError
    )


def fetch_page(url: str) -> requests.Response:
    for attempt in range(3):
        try:
            response = requests.get(url, headers=HEADERS, timeout=30)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            if not is_transient(error) or attempt == 2:
                raise
            delay = 2**attempt
            print(f"ABS request failed ({error}). Retrying in {delay}s.", flush=True)
            time.sleep(delay)


def fetch_release_links() -> pd.DataFrame:
    response = fetch_page(ABS_LABOUR_FORCE_URL)

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    releases = []

    for link in soup.find_all("a", href=True):
        title = " ".join(
            link.stripped_strings
        )

        if "Labour Force, Australia" not in title:
            continue

        reference_period = extract_reference_period(
            title
        )

        if reference_period is None:
            continue

        if reference_period.year < 2007:
            continue

        url = urljoin(
            ABS_LABOUR_FORCE_URL,
            link["href"],
        )

        releases.append(
            {
                "title": title,
                "reference_period_end": reference_period,
                "url": url,
            }
        )

    if not releases:
        raise ValueError("No dated Labour Force releases found on the ABS index.")
    df = pd.DataFrame(releases)

    return (
        df.drop_duplicates(
            subset=["reference_period_end"]
        )
        .sort_values("reference_period_end")
        .reset_index(drop=True)
    )


def parse_release_page(url: str):
    response = fetch_page(url)

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    text = soup.get_text(
        " ",
        strip=True,
    )

    return {
        "release_date": extract_release_date(text),
        "unemployment_rate_sa": (
            extract_unemployment_rate(text)
        ),
    }


def build_labour_force_data(releases: pd.DataFrame | None = None) -> pd.DataFrame:
    if releases is None:
        releases = fetch_release_links()

    print(
        f"Found {len(releases)} Labour Force releases."
    )

    # Preserve previously collected observations for dated ABS releases.
    cached = {}
    if OUTPUT_PATH.exists():
        history = pd.read_csv(OUTPUT_PATH, parse_dates=["reference_period_end", "release_date"])
        validate(history)
        cached = history.set_index(["reference_period_end", "url"])[
            ["release_date", "unemployment_rate_sa"]
        ].to_dict("index")

    rows = []
    for _, row in releases.iterrows():
        parsed = cached.get((row["reference_period_end"], row["url"]))
        if parsed is None:
            parsed = parse_release_page(row["url"])

        print(
            row["reference_period_end"].date(),
            "->",
            parsed["release_date"].date()
            if parsed["release_date"] is not None
            else "NO DATE",
            "| unemployment:",
            parsed["unemployment_rate_sa"],
        )

        rows.append(
            {
                **row.to_dict(),
                **parsed,
            }
        )

    df = pd.DataFrame(rows)

    return df


def validate(df: pd.DataFrame) -> None:
    if df["reference_period_end"].duplicated().any():
        raise ValueError(
            "Duplicate Labour Force reference periods."
        )

    if df["release_date"].isna().any():
        bad = df[df["release_date"].isna()]

        raise ValueError(
            f"Missing release dates:\n{bad}"
        )

    if df["unemployment_rate_sa"].isna().any():
        bad = df[
            df["unemployment_rate_sa"].isna()
        ]

        raise ValueError(
            f"Missing unemployment rates:\n{bad}"
        )

    if not (
        df["release_date"]
        > df["reference_period_end"]
    ).all():
        raise ValueError(
            "Unexpected Labour Force release timing."
        )


def save(df: pd.DataFrame) -> None:
    PROCESSED_DATA_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print()
    print(f"Saved {len(df)} releases to:")
    print(OUTPUT_PATH)


def refresh() -> None:
    try:
        releases = fetch_release_links()
    except requests.RequestException as error:
        if not is_transient(error) or not OUTPUT_PATH.exists():
            raise
        history = pd.read_csv(OUTPUT_PATH, parse_dates=["reference_period_end", "release_date"])
        validate(history)
        today = pd.Timestamp.now(tz="Australia/Sydney").tz_localize(None).normalize()
        # Only a completed month can have a published Labour Force result.
        latest = today.replace(day=1) - pd.Timedelta(days=1)
        if history["reference_period_end"].max() != latest or history["release_date"].max() > today:
            raise
        print(
            f"::warning::ABS index unavailable ({error}). Keeping validated Labour Force "
            f"data through {latest.date()} without rewriting the file."
        )
        return

    labour = build_labour_force_data(releases)

    validate(labour)

    print()
    print(labour.tail(12))

    save(labour)


if __name__ == "__main__":
    refresh()
