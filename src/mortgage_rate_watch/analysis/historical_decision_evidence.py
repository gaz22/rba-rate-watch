from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

import pandas as pd

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
)


STATEMENTS_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decision_statements.csv"
)

DECISIONS_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decisions.csv"
)


@dataclass(frozen=True)
class HistoricalDecisionEvidence:
    announcement_date: date
    effective_date: date

    actual_decision: str
    change_pct_points: float

    previous_cash_rate_pct: float
    new_cash_rate_pct: float

    release_number: str
    title: str
    source_url: str

    statement_text: str
    source_sha256: str

    def to_dict(
        self,
    ) -> dict[str, Any]:
        return asdict(self)


def _load_statements() -> pd.DataFrame:
    if not STATEMENTS_PATH.exists():
        raise FileNotFoundError(
            "RBA decision statements file "
            f"not found: {STATEMENTS_PATH}"
        )

    data = pd.read_csv(
        STATEMENTS_PATH,
        parse_dates=[
            "decision_date",
        ],
    )

    if data.empty:
        raise ValueError(
            "RBA decision statements file "
            "is empty."
        )

    required = {
        "decision_date",
        "release_number",
        "title",
        "source_url",
        "statement_text",
        "source_sha256",
    }

    missing = required - set(
        data.columns
    )

    if missing:
        raise ValueError(
            "RBA decision statements are "
            "missing required columns: "
            f"{sorted(missing)}"
        )

    data[
        "decision_date"
    ] = pd.to_datetime(
        data[
            "decision_date"
        ],
        errors="raise",
    )

    return data.sort_values(
        "decision_date"
    ).reset_index(
        drop=True
    )


def _load_decisions() -> pd.DataFrame:
    if not DECISIONS_PATH.exists():
        raise FileNotFoundError(
            "RBA decisions file "
            f"not found: {DECISIONS_PATH}"
        )

    data = pd.read_csv(
        DECISIONS_PATH,
        parse_dates=[
            "effective_date",
        ],
    )

    if data.empty:
        raise ValueError(
            "RBA decisions file is empty."
        )

    required = {
        "effective_date",
        "change_pct_points",
        "cash_rate_target_pct",
        "decision",
    }

    missing = required - set(
        data.columns
    )

    if missing:
        raise ValueError(
            "RBA decisions are missing "
            "required columns: "
            f"{sorted(missing)}"
        )

    data[
        "effective_date"
    ] = pd.to_datetime(
        data[
            "effective_date"
        ],
        errors="raise",
    )

    return data.sort_values(
        "effective_date"
    ).reset_index(
        drop=True
    )


def _find_statement(
    announcement_date: pd.Timestamp,
    statements: pd.DataFrame,
) -> pd.Series:
    matches = statements[
        statements[
            "decision_date"
        ].dt.normalize()
        == announcement_date
    ]

    if matches.empty:
        raise ValueError(
            "No RBA decision statement "
            "found for announcement date "
            f"{announcement_date.date()}."
        )

    if len(matches) > 1:
        raise ValueError(
            "Multiple RBA decision statements "
            "found for announcement date "
            f"{announcement_date.date()}."
        )

    return matches.iloc[0]


def _find_effective_decision(
    announcement_date: pd.Timestamp,
    decisions: pd.DataFrame,
) -> pd.Series:
    """
    RBA monetary-policy decisions normally
    become effective the following day.

    Use a short forward window rather than
    assuming exactly +1 day so the mapping
    remains explicit and robust.
    """

    candidates = decisions[
        (
            decisions[
                "effective_date"
            ]
            >= announcement_date
        )
        & (
            decisions[
                "effective_date"
            ]
            <= (
                announcement_date
                + pd.Timedelta(
                    days=4
                )
            )
        )
    ]

    if candidates.empty:
        raise ValueError(
            "No RBA effective decision "
            "could be matched to announcement "
            f"date {announcement_date.date()}."
        )

    return candidates.iloc[0]


def get_historical_decision_evidence(
    announcement_date: str | date | pd.Timestamp,
) -> HistoricalDecisionEvidence:
    announcement_date = pd.Timestamp(
        announcement_date
    ).normalize()

    statements = (
        _load_statements()
    )

    decisions = (
        _load_decisions()
    )

    statement = _find_statement(
        announcement_date,
        statements,
    )

    decision = _find_effective_decision(
        announcement_date,
        decisions,
    )

    change_pct_points = float(
        decision[
            "change_pct_points"
        ]
    )

    new_cash_rate_pct = float(
        decision[
            "cash_rate_target_pct"
        ]
    )

    previous_cash_rate_pct = (
        new_cash_rate_pct
        - change_pct_points
    )

    return HistoricalDecisionEvidence(
        announcement_date=(
            announcement_date.date()
        ),

        effective_date=(
            pd.Timestamp(
                decision[
                    "effective_date"
                ]
            ).date()
        ),

        actual_decision=str(
            decision[
                "decision"
            ]
        ),

        change_pct_points=(
            change_pct_points
        ),

        previous_cash_rate_pct=(
            previous_cash_rate_pct
        ),

        new_cash_rate_pct=(
            new_cash_rate_pct
        ),

        release_number=str(
            statement[
                "release_number"
            ]
        ),

        title=str(
            statement[
                "title"
            ]
        ),

        source_url=str(
            statement[
                "source_url"
            ]
        ),

        statement_text=str(
            statement[
                "statement_text"
            ]
        ),

        source_sha256=str(
            statement[
                "source_sha256"
            ]
        ),
    )


def main() -> None:
    evidence = (
        get_historical_decision_evidence(
            "2026-09-29"
        )
    )

    print(
        "Announcement date:",
        evidence.announcement_date,
    )

    print(
        "Effective date:",
        evidence.effective_date,
    )

    print(
        "Decision:",
        evidence.actual_decision,
    )

    print(
        "Previous rate:",
        evidence.previous_cash_rate_pct,
    )

    print(
        "New rate:",
        evidence.new_cash_rate_pct,
    )

    print(
        "Release:",
        evidence.release_number,
    )

    print(
        "Source:",
        evidence.source_url,
    )

    print()
    print(
        "Statement preview:"
    )

    print(
        evidence.statement_text[
            :800
        ]
    )


if __name__ == "__main__":
    main()