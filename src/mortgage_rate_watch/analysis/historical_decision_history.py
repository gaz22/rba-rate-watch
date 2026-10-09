from __future__ import annotations

from datetime import datetime
import os
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    DATA_DIR,
)

from mortgage_rate_watch.analysis.historical_decision_evidence import (
    get_historical_decision_evidence,
)

from mortgage_rate_watch.analysis.historical_decision_narrative import (
    DEFAULT_MODEL,
    PROMPT_VERSION,
    generate_historical_rba_rationale,
)


HISTORY_PATH = (
    DATA_DIR
    / "analysis"
    / "historical_rba_rationales.csv"
)


HISTORY_COLUMNS = [
    "announcement_date",
    "effective_date",
    "actual_decision",
    "change_pct_points",
    "previous_cash_rate_pct",
    "new_cash_rate_pct",
    "release_number",
    "source_url",
    "source_sha256",
    "rba_rationale",
    "llm_model",
    "llm_prompt_version",
    "llm_generated_at",
]


DATE_COLUMNS = [
    "announcement_date",
    "effective_date",
]


TIMESTAMP_COLUMNS = [
    "llm_generated_at",
]


TEXT_COLUMNS = [
    "actual_decision",
    "release_number",
    "source_url",
    "source_sha256",
    "rba_rationale",
    "llm_model",
    "llm_prompt_version",
]


def load_history() -> pd.DataFrame:
    if not HISTORY_PATH.exists():
        return pd.DataFrame(
            columns=HISTORY_COLUMNS
        )

    if HISTORY_PATH.stat().st_size == 0:
        return pd.DataFrame(
            columns=HISTORY_COLUMNS
        )

    history = pd.read_csv(
        HISTORY_PATH
    )

    # Forward compatibility if the schema
    # gains fields later.
    for column in HISTORY_COLUMNS:
        if column not in history.columns:
            history[column] = pd.NA

    history = history.reindex(
        columns=HISTORY_COLUMNS
    )

    for column in DATE_COLUMNS:
        if (
            column in history.columns
            and not history.empty
        ):
            history[column] = pd.to_datetime(
                history[column],
                errors="coerce",
            )

    for column in TIMESTAMP_COLUMNS:
        if (
            column in history.columns
            and not history.empty
        ):
            history[column] = pd.to_datetime(
                history[column],
                errors="coerce",
                utc=True,
            ).dt.tz_convert(
                "Australia/Sydney"
            )

    # Avoid pandas inferring empty text
    # columns as float columns.
    for column in TEXT_COLUMNS:
        history[column] = (
            history[column]
            .astype("object")
        )

    return history


def _save_history(
    history: pd.DataFrame,
) -> None:
    HISTORY_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    history.to_csv(
        HISTORY_PATH,
        index=False,
    )


def record_historical_rationale(
    announcement_date: str,
) -> bool:
    """
    Generate and persist one grounded historical
    RBA rationale.

    Returns:
        True  -> a new analysis was stored
        False -> the exact analysis already existed

    Immutability identity:
        announcement date
        + source SHA256
        + prompt version
        + LLM model

    This means a future source change, prompt
    revision or model change creates a new auditable
    version instead of silently overwriting history.
    """

    evidence = (
        get_historical_decision_evidence(
            announcement_date
        )
    )

    history = load_history()

    configured_model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    if not history.empty:
        existing = (
            (
                history[
                    "announcement_date"
                ].dt.date
                == evidence.announcement_date
            )
            & (
                history[
                    "source_sha256"
                ].astype(str)
                == evidence.source_sha256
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
                == configured_model
            )
        )

        if existing.any():
            print(
                "Historical rationale already "
                "stored for "
                f"{evidence.announcement_date} "
                f"using {PROMPT_VERSION}."
            )

            return False

    print(
        "Generating historical rationale for "
        f"{evidence.announcement_date} "
        f"({evidence.actual_decision})..."
    )

    generated = (
        generate_historical_rba_rationale(
            evidence
        )
    )

    generated_at = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    )

    row = {
        "announcement_date":
            evidence.announcement_date,

        "effective_date":
            evidence.effective_date,

        "actual_decision":
            evidence.actual_decision,

        "change_pct_points":
            evidence.change_pct_points,

        "previous_cash_rate_pct":
            evidence.previous_cash_rate_pct,

        "new_cash_rate_pct":
            evidence.new_cash_rate_pct,

        "release_number":
            evidence.release_number,

        "source_url":
            evidence.source_url,

        "source_sha256":
            evidence.source_sha256,

        "rba_rationale":
            generated[
                "rba_rationale"
            ],

        "llm_model":
            generated[
                "llm_model"
            ],

        "llm_prompt_version":
            generated[
                "llm_prompt_version"
            ],

        "llm_generated_at":
            generated_at,
    }

    updated = pd.concat(
        [
            history,
            pd.DataFrame(
                [row]
            ),
        ],
        ignore_index=True,
    )

    updated = updated.reindex(
        columns=HISTORY_COLUMNS
    )

    updated[
        "announcement_date"
    ] = pd.to_datetime(
        updated[
            "announcement_date"
        ]
    )

    updated[
        "effective_date"
    ] = pd.to_datetime(
        updated[
            "effective_date"
        ]
    )

    updated[
        "llm_generated_at"
    ] = pd.to_datetime(
        updated[
            "llm_generated_at"
        ],
        utc=True,
    ).dt.tz_convert(
        "Australia/Sydney"
    )

    _save_history(
        updated
    )

    print(
        "Stored historical rationale for "
        f"{evidence.announcement_date}."
    )

    return True


def main() -> None:
    record_historical_rationale(
        "2026-09-29"
    )

def get_stored_historical_rationale(
    announcement_date: str | pd.Timestamp,
) -> dict[str, object] | None:
    """
    Return the currently valid stored rationale for
    one historical RBA announcement.

    This function NEVER calls the LLM.

    A stored rationale is considered current only if
    its:
    - source hash
    - prompt version
    - LLM model

    match the current configuration.
    """

    target_date = pd.Timestamp(
        announcement_date
    ).normalize()

    history = load_history()

    if history.empty:
        return None

    date_matches = history[
        history[
            "announcement_date"
        ].dt.normalize()
        == target_date
    ].copy()

    if date_matches.empty:
        return None

    # Load the current official evidence only after
    # confirming that an analysis has previously
    # been stored for this date.
    evidence = (
        get_historical_decision_evidence(
            target_date
        )
    )

    configured_model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    current = date_matches[
        (
            date_matches[
                "source_sha256"
            ].astype(str)
            == evidence.source_sha256
        )
        & (
            date_matches[
                "llm_prompt_version"
            ].astype(str)
            == PROMPT_VERSION
        )
        & (
            date_matches[
                "llm_model"
            ].astype(str)
            == configured_model
        )
    ].copy()

    if current.empty:
        return None

    # Duplicate protection should normally mean
    # there is exactly one row. If legacy data ever
    # contains duplicates, use the earliest stored
    # immutable version.
    current = current.sort_values(
        "llm_generated_at"
    )

    row = current.iloc[0]

    generated_at = pd.Timestamp(
        row[
            "llm_generated_at"
        ]
    )

    return {
        "announcement_date":
            pd.Timestamp(
                row[
                    "announcement_date"
                ]
            ).date(),

        "effective_date":
            pd.Timestamp(
                row[
                    "effective_date"
                ]
            ).date(),

        "actual_decision":
            str(
                row[
                    "actual_decision"
                ]
            ),

        "change_pct_points":
            float(
                row[
                    "change_pct_points"
                ]
            ),

        "previous_cash_rate_pct":
            float(
                row[
                    "previous_cash_rate_pct"
                ]
            ),

        "new_cash_rate_pct":
            float(
                row[
                    "new_cash_rate_pct"
                ]
            ),

        "release_number":
            str(
                row[
                    "release_number"
                ]
            ),

        "source_url":
            str(
                row[
                    "source_url"
                ]
            ),

        "source_sha256":
            str(
                row[
                    "source_sha256"
                ]
            ),

        "rba_rationale":
            str(
                row[
                    "rba_rationale"
                ]
            ),

        "llm_model":
            str(
                row[
                    "llm_model"
                ]
            ),

        "llm_prompt_version":
            str(
                row[
                    "llm_prompt_version"
                ]
            ),

        "llm_generated_at":
            generated_at.to_pydatetime(),
    }

def list_stored_historical_rationales(
) -> list[dict[str, object]]:
    """
    List historical RBA rationales that are
    current for the configured model, prompt
    version and official source hash.

    This function NEVER calls the LLM.
    """

    history = load_history()

    if history.empty:
        return []

    configured_model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    current = history[
        (
            history[
                "llm_prompt_version"
            ].astype(str)
            == PROMPT_VERSION
        )
        & (
            history[
                "llm_model"
            ].astype(str)
            == configured_model
        )
    ].copy()

    if current.empty:
        return []

    statements = pd.read_csv(
        (
            DATA_DIR
            / "processed"
            / "rba_decision_statements.csv"
        ),
        parse_dates=[
            "decision_date",
        ],
    )

    statements = statements[
        [
            "decision_date",
            "source_sha256",
        ]
    ].copy()

    statements = statements.rename(
        columns={
            "decision_date":
                "announcement_date",
            "source_sha256":
                "current_source_sha256",
        }
    )

    current = current.merge(
        statements,
        on="announcement_date",
        how="left",
    )

    current = current[
        current[
            "source_sha256"
        ].astype(str)
        == current[
            "current_source_sha256"
        ].astype(str)
    ]

    if current.empty:
        return []

    # If historical versions somehow exist for
    # the same date, expose only the earliest
    # immutable version matching the current
    # configuration.
    current = (
        current.sort_values(
            [
                "announcement_date",
                "llm_generated_at",
            ],
            ascending=[
                False,
                True,
            ],
        )
        .drop_duplicates(
            subset=[
                "announcement_date",
            ],
            keep="first",
        )
    )

    results: list[
        dict[str, object]
    ] = []

    for _, row in current.iterrows():
        results.append(
            {
                "announcement_date":
                    pd.Timestamp(
                        row[
                            "announcement_date"
                        ]
                    ).date(),

                "effective_date":
                    pd.Timestamp(
                        row[
                            "effective_date"
                        ]
                    ).date(),

                "actual_decision":
                    str(
                        row[
                            "actual_decision"
                        ]
                    ),

                "new_cash_rate_pct":
                    float(
                        row[
                            "new_cash_rate_pct"
                        ]
                    ),

                "release_number":
                    str(
                        row[
                            "release_number"
                        ]
                    ),
            }
        )

    return results

if __name__ == "__main__":
    main()