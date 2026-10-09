from __future__ import annotations

import argparse
import os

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


def _load_available_statements() -> pd.DataFrame:
    if not STATEMENTS_PATH.exists():
        raise FileNotFoundError(
            "RBA decision statements file "
            f"not found: {STATEMENTS_PATH}"
        )

    statements = pd.read_csv(
        STATEMENTS_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    if statements.empty:
        raise ValueError(
            "RBA decision statements file "
            "is empty."
        )

    required = {
        "decision_date",
        "source_sha256",
    }

    missing = required - set(
        statements.columns
    )

    if missing:
        raise ValueError(
            "RBA decision statements are "
            "missing required columns: "
            f"{sorted(missing)}"
        )

    statements[
        "decision_date"
    ] = pd.to_datetime(
        statements[
            "decision_date"
        ],
        errors="raise",
    )

    return statements


def _already_stored(
    *,
    history: pd.DataFrame,
    announcement_date: pd.Timestamp,
    source_sha256: str,
    model: str,
) -> bool:
    if history.empty:
        return False

    matches = (
        (
            history[
                "announcement_date"
            ].dt.date
            == announcement_date.date()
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
            == PROMPT_VERSION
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
    *,
    limit: int,
    oldest_first: bool = False,
) -> list[pd.Timestamp]:
    if limit < 1:
        raise ValueError(
            "limit must be at least 1."
        )

    statements = (
        _load_available_statements()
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

    history = load_history()

    model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    missing_dates: list[
        pd.Timestamp
    ] = []

    for _, row in statements.iterrows():
        decision_date = pd.Timestamp(
            row[
                "decision_date"
            ]
        ).normalize()

        source_sha256 = str(
            row[
                "source_sha256"
            ]
        )

        if _already_stored(
            history=history,
            announcement_date=decision_date,
            source_sha256=source_sha256,
            model=model,
        ):
            continue

        missing_dates.append(
            decision_date
        )

        if len(missing_dates) >= limit:
            break

    return missing_dates


def backfill(
    *,
    limit: int,
    oldest_first: bool = False,
    dry_run: bool = False,
) -> tuple[int, int, int]:
    missing_dates = (
        get_missing_decisions(
            limit=limit,
            oldest_first=oldest_first,
        )
    )

    if not missing_dates:
        print(
            "No historical rationales "
            "need backfilling."
        )

        return 0, 0, 0

    print(
        f"Historical rationales queued: "
        f"{len(missing_dates)}"
    )

    print(
        "Order:",
        (
            "oldest first"
            if oldest_first
            else "newest first"
        ),
    )

    print(
        "Prompt version:",
        PROMPT_VERSION,
    )

    print(
        "Model:",
        os.environ.get(
            "GROQ_MODEL",
            DEFAULT_MODEL,
        ),
    )

    print()

    for decision_date in missing_dates:
        print(
            "-",
            decision_date.date(),
        )

    if dry_run:
        print()
        print(
            "Dry run only. "
            "No Groq calls were made."
        )

        return (
            len(missing_dates),
            0,
            0,
        )

    stored = 0
    failed = 0

    for decision_date in missing_dates:
        print()
        print(
            "=" * 70
        )

        print(
            "Processing:",
            decision_date.date(),
        )

        print(
            "=" * 70
        )

        try:
            created = (
                record_historical_rationale(
                    decision_date.date().isoformat()
                )
            )

        except Exception as exc:
            failed += 1

            print(
                "Historical rationale "
                "generation failed:"
            )

            print(
                f"{type(exc).__name__}: "
                f"{exc}"
            )

            continue

        if created:
            stored += 1

    print()
    print(
        "Backfill summary"
    )

    print(
        "----------------"
    )

    print(
        "Queued:",
        len(missing_dates),
    )

    print(
        "Stored:",
        stored,
    )

    print(
        "Failed:",
        failed,
    )

    return (
        len(missing_dates),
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
            "Maximum number of new "
            "historical rationales to process."
        ),
    )

    parser.add_argument(
        "--oldest-first",
        action="store_true",
        help=(
            "Process oldest missing "
            "decisions first. Default is "
            "newest first."
        ),
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Show which decisions would "
            "be processed without calling "
            "the LLM."
        ),
    )

    args = parser.parse_args()

    backfill(
        limit=args.limit,
        oldest_first=args.oldest_first,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()