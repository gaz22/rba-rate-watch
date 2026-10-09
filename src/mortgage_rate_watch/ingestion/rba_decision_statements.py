from __future__ import annotations

from datetime import datetime
import hashlib
import re
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
import pandas as pd
import requests

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
)


BASE_URL = "https://www.rba.gov.au"

OUTPUT_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decision_statements.csv"
)

START_YEAR = 2008

USER_AGENT = (
    "rba-rate-watch/0.1 "
    "(historical monetary-policy research)"
)


OUTPUT_COLUMNS = [
    "decision_date",
    "release_number",
    "title",
    "source_url",
    "statement_text",
    "retrieved_at",
    "source_sha256",
]


def _normalise_text(
    value: str,
) -> str:
    value = value.replace(
        "\xa0",
        " ",
    )

    value = re.sub(
        r"\s+",
        " ",
        value,
    )

    return value.strip()


def _request(
    url: str,
) -> requests.Response:
    response = requests.get(
        url,
        timeout=30,
        headers={
            "User-Agent":
                USER_AGENT,
        },
    )

    response.raise_for_status()

    return response


def _archive_url(
    year: int,
) -> str:
    current_year = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    ).year

    if year == current_year:
        return (
            f"{BASE_URL}/monetary-policy/"
            "int-rate-decisions/"
        )

    return (
        f"{BASE_URL}/monetary-policy/"
        f"int-rate-decisions/{year}/"
    )


def _extract_statement_links(
    year: int,
) -> list[str]:
    """
    Return official RBA media-release URLs
    linked from the monetary-policy decision
    archive for one year.
    """

    url = _archive_url(
        year
    )

    response = _request(
        url
    )

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    links: list[str] = []

    for anchor in soup.find_all(
        "a",
        href=True,
    ):
        href = str(
            anchor["href"]
        )

        absolute_url = urljoin(
            BASE_URL,
            href,
        )

        if (
            "/media-releases/"
            not in absolute_url
        ):
            continue

        if not re.search(
            r"/media-releases/\d{4}/"
            r"mr-\d{2}-\d+\.html$",
            absolute_url,
        ):
            continue

        links.append(
            absolute_url
        )

    # Preserve archive order while removing
    # duplicates.
    return list(
        dict.fromkeys(
            links
        )
    )


def _extract_release_number(
    soup: BeautifulSoup,
) -> str:
    text = _normalise_text(
        soup.get_text(
            " ",
            strip=True,
        )
    )

    match = re.search(
        r"\bNumber\s+"
        r"(\d{4}-\d+)\b",
        text,
        flags=re.IGNORECASE,
    )

    if match is None:
        raise ValueError(
            "Could not find media-release "
            "number."
        )

    return match.group(1)


def _extract_decision_date(
    soup: BeautifulSoup,
) -> pd.Timestamp:
    text = _normalise_text(
        soup.get_text(
            " ",
            strip=True,
        )
    )

    match = re.search(
        r"\bDate\s+"
        r"(\d{1,2}\s+"
        r"[A-Za-z]+\s+"
        r"\d{4})\b",
        text,
        flags=re.IGNORECASE,
    )

    if match is None:
        raise ValueError(
            "Could not find media-release "
            "date."
        )

    return pd.Timestamp(
        match.group(1)
    ).normalize()


def _extract_title(
    soup: BeautifulSoup,
) -> str:
    heading = soup.find(
        "h1"
    )

    if heading is None:
        raise ValueError(
            "Could not find media-release "
            "title."
        )

    return _normalise_text(
        heading.get_text(
            " ",
            strip=True,
        )
    )


def _find_main_content(
    soup: BeautifulSoup,
):
    """
    Find the main RBA article body.

    The site has changed markup over time,
    so use a small set of fallbacks rather
    than relying on one CSS class.
    """

    selectors = [
        "main",
        "article",
        "#content",
        ".content",
        ".page-content",
    ]

    for selector in selectors:
        node = soup.select_one(
            selector
        )

        if node is not None:
            return node

    raise ValueError(
        "Could not locate media-release "
        "content."
    )


def _extract_statement_text(
    soup: BeautifulSoup,
) -> str:
    """
    Extract substantive policy-statement text.

    Excludes page navigation, enquiry details,
    footer content and unrelated site chrome.
    """

    content = _find_main_content(
        soup
    )

    paragraphs: list[str] = []

    started = False

    for element in content.find_all(
        [
            "p",
            "h2",
        ]
    ):
        text = _normalise_text(
            element.get_text(
                " ",
                strip=True,
            )
        )

        if not text:
            continue

        lower = text.lower()

        # Skip metadata before the actual
        # statement begins.
        if not started:
            if (
                "at its meeting"
                in lower
                and "board"
                in lower
                and "cash rate"
                in lower
            ):
                started = True

            else:
                continue

        # Stop before contact/footer material.
        if lower in {
            "enquiries",
            "for enquiries",
        }:
            break

        if (
            lower.startswith(
                "communications department"
            )
            or lower.startswith(
                "external communications"
            )
        ):
            break

        # Keep meaningful section headings,
        # such as "Decision".
        paragraphs.append(
            text
        )

    if not paragraphs:
        raise ValueError(
            "Could not extract policy "
            "statement text."
        )

    return "\n\n".join(
        paragraphs
    )


def fetch_statement(
    url: str,
) -> dict[str, object]:
    response = _request(
        url
    )

    soup = BeautifulSoup(
        response.text,
        "html.parser",
    )

    statement_text = (
        _extract_statement_text(
            soup
        )
    )

    source_sha256 = hashlib.sha256(
        statement_text.encode(
            "utf-8"
        )
    ).hexdigest()

    retrieved_at = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    ).isoformat()

    return {
        "decision_date":
            _extract_decision_date(
                soup
            ),

        "release_number":
            _extract_release_number(
                soup
            ),

        "title":
            _extract_title(
                soup
            ),

        "source_url":
            url,

        "statement_text":
            statement_text,

        "retrieved_at":
            retrieved_at,

        "source_sha256":
            source_sha256,
    }


def fetch_rba_decision_statements(
    start_year: int = START_YEAR,
) -> pd.DataFrame:
    current_year = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    ).year

    records: list[
        dict[str, object]
    ] = []

    for year in range(
        start_year,
        current_year + 1,
    ):
        print()
        print(
            f"Fetching RBA monetary-policy "
            f"decision links for {year}..."
        )

        urls = (
            _extract_statement_links(
                year
            )
        )

        print(
            f"Found {len(urls)} "
            "decision release links."
        )

        for url in urls:
            print(
                f"Fetching {url}"
            )

            try:
                record = (
                    fetch_statement(
                        url
                    )
                )

            except (
                requests.RequestException,
                ValueError,
            ) as exc:
                print(
                    "Skipping release because "
                    f"it could not be parsed: "
                    f"{exc}"
                )

                continue

            records.append(
                record
            )

    if not records:
        raise ValueError(
            "No RBA decision statements "
            "were retrieved."
        )

    data = pd.DataFrame(
        records,
        columns=OUTPUT_COLUMNS,
    )

    data[
        "decision_date"
    ] = pd.to_datetime(
        data[
            "decision_date"
        ]
    )

    data = (
        data.drop_duplicates(
            subset=[
                "decision_date",
                "source_url",
            ],
            keep="last",
        )
        .sort_values(
            "decision_date"
        )
        .reset_index(
            drop=True
        )
    )

    return data


def save_rba_decision_statements(
    data: pd.DataFrame,
) -> None:
    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    data.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print()
    print(
        f"Saved {len(data)} RBA "
        "decision statements to:"
    )

    print(
        OUTPUT_PATH
    )


def main() -> None:
    data = (
        fetch_rba_decision_statements()
    )

    save_rba_decision_statements(
        data
    )

    print()
    print(
        "Latest statement:"
    )

    latest = (
        data.iloc[-1]
    )

    print(
        latest[
            [
                "decision_date",
                "release_number",
                "title",
                "source_url",
            ]
        ].to_string()
    )


if __name__ == "__main__":
    main()