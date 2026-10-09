from __future__ import annotations

import argparse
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


def _is_footer_start(
    text: str,
) -> bool:
    lower = text.lower()

    if lower in {
        "enquiries",
        "for enquiries",
    }:
        return True

    if (
        lower.startswith(
            "communications department"
        )
        or lower.startswith(
            "external communications"
        )
        or lower.startswith(
            "media and communications"
        )
    ):
        return True

    return False


def _extract_standard_statement_text(
    soup: BeautifulSoup,
) -> str:
    """
    Preserve the original extraction behaviour.

    This is intentionally kept separate from the
    structured fallback so statements that were
    already successfully ingested retain the same
    statement text and therefore the same SHA256.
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

        if _is_footer_start(
            text
        ):
            break

        paragraphs.append(
            text
        )

    if not paragraphs:
        raise ValueError(
            "Standard policy-statement "
            "pattern not found."
        )

    return "\n\n".join(
        paragraphs
    )


def _is_structured_decision_intro(
    text: str,
) -> bool:
    """
    Detect decision introductions where the
    actual policy settings are placed in a list
    immediately after the introductory paragraph.

    Examples include:
    - 'At its meeting today, the Board decided to:'
    - 'At its meeting today, the Board decided on
       a package ...'
    - 'At a meeting yesterday, the Reserve Bank
       Board agreed to ...'
    """

    lower = text.lower()

    if "board" not in lower:
        return False

    action_words = (
        "decided",
        "agreed",
        "resolved",
        "reaffirmed",
    )

    if not any(
        word in lower
        for word in action_words
    ):
        return False

    context_words = (
        "meeting",
        "cash rate",
        "package",
        "policy settings",
    )

    return any(
        word in lower
        for word in context_words
    )


def _extract_structured_statement_text(
    soup: BeautifulSoup,
) -> str:
    """
    Fallback for RBA statements where the policy
    decision is split between an introductory
    paragraph and subsequent list items.

    This covers, among others, several COVID-era
    package decisions and the July-December 2021
    decision format.
    """

    content = _find_main_content(
        soup
    )

    blocks: list[
        tuple[str, str]
    ] = []

    for element in content.find_all(
        [
            "p",
            "h2",
            "li",
        ]
    ):
        # If a paragraph is nested inside an <li>,
        # use the parent list item's combined text
        # instead of recording it twice.
        if (
            element.name
            in {
                "p",
                "h2",
            }
            and element.find_parent(
                "li"
            )
            is not None
        ):
            continue

        text = _normalise_text(
            element.get_text(
                " ",
                strip=True,
            )
        )

        if not text:
            continue

        blocks.append(
            (
                str(
                    element.name
                ),
                text,
            )
        )

    started = False
    statement_parts: list[str] = []

    for element_name, text in blocks:
        if not started:
            if not (
                _is_structured_decision_intro(
                    text
                )
            ):
                continue

            started = True

        if _is_footer_start(
            text
        ):
            break

        if element_name == "li":
            statement_parts.append(
                f"- {text}"
            )
        else:
            statement_parts.append(
                text
            )

    if not statement_parts:
        raise ValueError(
            "Could not extract structured "
            "policy statement text."
        )

    return "\n\n".join(
        statement_parts
    )


def _extract_statement_text(
    soup: BeautifulSoup,
) -> str:
    """
    Extract substantive policy-statement text.

    First use the original paragraph-based
    extractor so already-valid historical
    statements retain identical text and hashes.

    If that pattern is not present, fall back to
    a structured parser that understands policy
    decisions expressed through list items.
    """

    try:
        return (
            _extract_standard_statement_text(
                soup
            )
        )

    except ValueError:
        return (
            _extract_structured_statement_text(
                soup
            )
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


def _load_existing_statements(
) -> pd.DataFrame:
    """
    Load the existing statement cache.

    Existing successfully parsed statements are
    reused by default so historical hashes and
    retrieval timestamps remain stable.
    """

    if not OUTPUT_PATH.exists():
        return pd.DataFrame(
            columns=OUTPUT_COLUMNS
        )

    if OUTPUT_PATH.stat().st_size == 0:
        return pd.DataFrame(
            columns=OUTPUT_COLUMNS
        )

    existing = pd.read_csv(
        OUTPUT_PATH
    )

    missing_columns = (
        set(
            OUTPUT_COLUMNS
        )
        - set(
            existing.columns
        )
    )

    if missing_columns:
        raise ValueError(
            "Existing RBA statement data is "
            "missing required columns: "
            f"{sorted(missing_columns)}"
        )

    existing = existing.reindex(
        columns=OUTPUT_COLUMNS
    )

    existing[
        "decision_date"
    ] = pd.to_datetime(
        existing[
            "decision_date"
        ]
    )

    return existing


def fetch_rba_decision_statements(
    start_year: int = START_YEAR,
    *,
    force_refresh: bool = False,
) -> pd.DataFrame:
    current_year = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    ).year

    existing = (
        _load_existing_statements()
    )

    existing_by_url: dict[
        str,
        dict[str, object],
    ] = {}

    if (
        not force_refresh
        and not existing.empty
    ):
        for _, row in (
            existing.iterrows()
        ):
            existing_by_url[
                str(
                    row[
                        "source_url"
                    ]
                )
            ] = row.to_dict()

    records: list[
        dict[str, object]
    ] = []

    reused_count = 0
    fetched_count = 0
    skipped_count = 0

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
            cached = (
                existing_by_url.get(
                    url
                )
            )

            if cached is not None:
                records.append(
                    cached
                )

                reused_count += 1

                continue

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
                    "it could not be parsed: "
                    f"{exc}"
                )

                skipped_count += 1

                continue

            records.append(
                record
            )

            fetched_count += 1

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

    print()
    print(
        "Statement ingestion summary"
    )
    print(
        "---------------------------"
    )
    print(
        f"Reused: {reused_count}"
    )
    print(
        f"Fetched: {fetched_count}"
    )
    print(
        f"Skipped: {skipped_count}"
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
    parser = argparse.ArgumentParser(
        description=(
            "Fetch official RBA monetary-policy "
            "decision statements."
        )
    )

    parser.add_argument(
        "--force-refresh",
        action="store_true",
        help=(
            "Refetch and reparse all historical "
            "statements instead of reusing the "
            "existing statement cache."
        ),
    )

    args = parser.parse_args()

    data = (
        fetch_rba_decision_statements(
            force_refresh=(
                args.force_refresh
            )
        )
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