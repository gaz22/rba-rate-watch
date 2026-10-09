from __future__ import annotations

import argparse
from datetime import date
import os
import time

import pandas as pd

from mortgage_rate_watch.analysis.historical_decision_evidence import (
    STATEMENTS_PATH,
)

from mortgage_rate_watch.analysis.historical_decision_history import (
    load_history,
    record_historical_rationale,
)

from mortgage_rate_watch.analysis.historical_decision_narrative import (
    DEFAULT_MODEL,
    PROMPT_VERSION,
)


DEFAULT_LIMIT = 5
DEFAULT_DELAY_SECONDS = 2.0
DEFAULT_RETRIES = 2
DEFAULT_RETRY_DELAY_SECONDS = 5.0


def _load_available_statements(
) -> pd.DataFrame:
    if not STATEMENTS_PATH.exists():
        raise FileNotFoundError(
            "Historical RBA statement data "
            f"does not exist: {STATEMENTS_PATH}"
        )

    statements = pd.read_csv(
        STATEMENTS_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    required_columns = {
        "decision_date",
        "source_sha256",
    }

    missing_columns = (
        required_columns
        - set(
            statements.columns
        )
    )

    if missing_columns:
        raise ValueError(
            "Historical RBA statement data "
            "is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    statements = statements[
        [
            "decision_date",
            "source_sha256",
        ]
    ].copy()

    statements = statements.dropna(
        subset=[
            "decision_date",
            "source_sha256",
        ]
    )

    statements[
        "source_sha256"
    ] = (
        statements[
            "source_sha256"
        ]
        .astype(str)
    )

    statements = (
        statements
        .drop_duplicates(
            subset=[
                "decision_date",
                "source_sha256",
            ],
            keep="first",
        )
        .reset_index(
            drop=True
        )
    )

    return statements


def _already_stored(
    history: pd.DataFrame,
    *,
    announcement_date: date,
    source_sha256: str,
    prompt_version: str,
    model: str,
) -> bool:
    if history.empty:
        return False

    matches = (
        (
            history[
                "announcement_date"
            ].dt.date
            == announcement_date
        )
        & (
            history[
                "source_sha256"
            ].astype(str)
            == source_sha256
        )
        & (
            history[
                "llm_prompt_version"
            ].astype(str)
            == prompt_version
        )
        & (
            history[
                "llm_model"
            ].astype(str)
            == model
        )
    )

    return bool(
        matches.any()
    )


def get_missing_decisions(
    limit: int,
    *,
    oldest_first: bool = False,
) -> list[date]:
    if limit < 1:
        raise ValueError(
            "limit must be at least 1."
        )

    statements = (
        _load_available_statements()
    )

    history = load_history()

    configured_model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    statements = (
        statements.sort_values(
            "decision_date",
            ascending=oldest_first,
        )
        .reset_index(
            drop=True
        )
    )

    missing: list[date] = []

    for _, row in (
        statements.iterrows()
    ):
        announcement_date = (
            pd.Timestamp(
                row[
                    "decision_date"
                ]
            ).date()
        )

        source_sha256 = str(
            row[
                "source_sha256"
            ]
        )

        if _already_stored(
            history,
            announcement_date=(
                announcement_date
            ),
            source_sha256=(
                source_sha256
            ),
            prompt_version=(
                PROMPT_VERSION
            ),
            model=(
                configured_model
            ),
        ):
            continue

        missing.append(
            announcement_date
        )

        if len(missing) >= limit:
            break

    return missing


def _record_with_retry(
    announcement_date: date,
    *,
    retries: int,
    retry_delay_seconds: float,
) -> bool:
    """
    Record one historical rationale.

    retries is the number of additional attempts
    after the initial attempt.

    Retry waits use exponential backoff:
        retry 1 -> base delay
        retry 2 -> base delay * 2
        retry 3 -> base delay * 4
    """

    total_attempts = (
        retries + 1
    )

    for attempt in range(
        1,
        total_attempts + 1,
    ):
        try:
            return (
                record_historical_rationale(
                    announcement_date.isoformat()
                )
            )

        except Exception as exc:
            if attempt >= total_attempts:
                raise

            delay = (
                retry_delay_seconds
                * (
                    2
                    ** (
                        attempt - 1
                    )
                )
            )

            print()
            print(
                "Historical rationale generation "
                "failed:"
            )
            print(
                f"{type(exc).__name__}: {exc}"
            )
            print(
                "Retrying "
                f"({attempt}/{retries}) "
                f"in {delay:.1f} seconds..."
            )

            if delay > 0:
                time.sleep(
                    delay
                )

    return False


def backfill(
    limit: int = DEFAULT_LIMIT,
    *,
    oldest_first: bool = False,
    dry_run: bool = False,
    delay_seconds: float = (
        DEFAULT_DELAY_SECONDS
    ),
    retries: int = DEFAULT_RETRIES,
    retry_delay_seconds: float = (
        DEFAULT_RETRY_DELAY_SECONDS
    ),
) -> tuple[int, int, int]:
    if limit < 1:
        raise ValueError(
            "limit must be at least 1."
        )

    if delay_seconds < 0:
        raise ValueError(
            "delay_seconds cannot be negative."
        )

    if retries < 0:
        raise ValueError(
            "retries cannot be negative."
        )

    if retry_delay_seconds < 0:
        raise ValueError(
            "retry_delay_seconds cannot "
            "be negative."
        )

    decisions = get_missing_decisions(
        limit,
        oldest_first=oldest_first,
    )

    configured_model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    print(
        "Historical rationales queued: "
        f"{len(decisions)}"
    )

    print(
        "Order: "
        + (
            "oldest first"
            if oldest_first
            else "newest first"
        )
    )

    print(
        "Prompt version: "
        f"{PROMPT_VERSION}"
    )

    print(
        "Model: "
        f"{configured_model}"
    )

    if not dry_run:
        print(
            "Delay between decisions: "
            f"{delay_seconds:.1f}s"
        )

        print(
            "Retries per decision: "
            f"{retries}"
        )

        print(
            "Initial retry delay: "
            f"{retry_delay_seconds:.1f}s"
        )

    print()

    for announcement_date in decisions:
        print(
            f"- {announcement_date}"
        )

    if dry_run:
        print()
        print(
            "Dry run only. "
            "No Groq calls were made."
        )

        return (
            len(decisions),
            0,
            0,
        )

    if not decisions:
        print()
        print(
            "Nothing to backfill."
        )

        return (
            0,
            0,
            0,
        )

    stored = 0
    failed = 0

    for index, announcement_date in enumerate(
        decisions
    ):
        print()
        print(
            "=" * 70
        )

        print(
            "Processing: "
            f"{announcement_date}"
        )

        print(
            "=" * 70
        )

        try:
            created = _record_with_retry(
                announcement_date,
                retries=retries,
                retry_delay_seconds=(
                    retry_delay_seconds
                ),
            )

            if created:
                stored += 1

        except Exception as exc:
            failed += 1

            print()
            print(
                "Historical rationale generation "
                "failed after all attempts:"
            )

            print(
                f"{type(exc).__name__}: {exc}"
            )

        is_last = (
            index
            == len(decisions) - 1
        )

        if (
            not is_last
            and delay_seconds > 0
        ):
            print()
            print(
                "Waiting "
                f"{delay_seconds:.1f} seconds "
                "before the next decision..."
            )

            time.sleep(
                delay_seconds
            )

    print()
    print(
        "Backfill summary"
    )

    print(
        "----------------"
    )

    print(
        f"Queued: {len(decisions)}"
    )

    print(
        f"Stored: {stored}"
    )

    print(
        f"Failed: {failed}"
    )

    return (
        len(decisions),
        stored,
        failed,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill grounded historical "
            "RBA decision rationales."
        )
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=(
            "Maximum number of missing "
            "historical decisions to process."
        ),
    )

    parser.add_argument(
        "--oldest-first",
        action="store_true",
        help=(
            "Process the oldest missing "
            "decisions first instead of "
            "the newest."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Show which decisions would be "
            "processed without calling Groq."
        ),
    )

    parser.add_argument(
        "--delay-seconds",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help=(
            "Seconds to wait between "
            "historical decisions. "
            f"Default: {DEFAULT_DELAY_SECONDS}."
        ),
    )

    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help=(
            "Number of retries after a "
            "failed generation attempt. "
            f"Default: {DEFAULT_RETRIES}."
        ),
    )

    parser.add_argument(
        "--retry-delay-seconds",
        type=float,
        default=(
            DEFAULT_RETRY_DELAY_SECONDS
        ),
        help=(
            "Initial retry delay in seconds. "
            "Subsequent retries use exponential "
            "backoff. "
            "Default: "
            f"{DEFAULT_RETRY_DELAY_SECONDS}."
        ),
    )

    args = parser.parse_args()

    backfill(
        limit=args.limit,
        oldest_first=(
            args.oldest_first
        ),
        dry_run=args.dry_run,
        delay_seconds=(
            args.delay_seconds
        ),
        retries=args.retries,
        retry_delay_seconds=(
            args.retry_delay_seconds
        ),
    )


if __name__ == "__main__":
    main()