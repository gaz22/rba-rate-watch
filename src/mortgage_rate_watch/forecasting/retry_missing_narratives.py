from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
from pandas.errors import EmptyDataError

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
)
from mortgage_rate_watch.forecasting.explanation_history import (
    get_stored_forecast_explanation,
)
from mortgage_rate_watch.forecasting.narrative import (
    generate_forecast_narrative,
)


NARRATIVE_COLUMNS = [
    "llm_narrative",
    "llm_model",
    "llm_generated_at",
    "llm_prompt_version",
]


def _is_blank(
    value: object,
) -> bool:
    if pd.isna(value):
        return True

    if (
        isinstance(value, str)
        and not value.strip()
    ):
        return True

    return False


def retry_missing_narratives(
) -> tuple[int, int]:
    """
    Retry LLM narrative generation for
    genuine live forecasts that were already
    recorded but have no stored narrative.

    The underlying forecast, model evidence,
    and deterministic explanation are never
    changed.

    Returns:
        (narratives_missing, narratives_added)
    """

    if not LIVE_FORECASTS_PATH.exists():
        print(
            "No live forecast history exists."
        )
        return 0, 0

    if (
        LIVE_FORECASTS_PATH
        .stat()
        .st_size
        == 0
    ):
        print(
            "Live forecast history is empty."
        )
        return 0, 0

    try:
        history = pd.read_csv(
            LIVE_FORECASTS_PATH
        )

    except EmptyDataError:
        print(
            "Live forecast history is empty."
        )
        return 0, 0

    if history.empty:
        print(
            "No stored live forecasts."
        )
        return 0, 0

    required_columns = {
        "decision_date",
        "horizon_days",
        "recorded_at",
        *NARRATIVE_COLUMNS,
    }

    missing_columns = (
        required_columns
        - set(history.columns)
    )

    if missing_columns:
        raise ValueError(
            "Live forecast history is "
            "missing narrative columns: "
            f"{sorted(missing_columns)}"
        )

    # Empty narrative columns are often inferred
    # by pandas as float64 because they contain
    # only NaN values. Convert them to object so
    # generated string values can be stored.
    for column in NARRATIVE_COLUMNS:
        history[column] = (
            history[column]
            .astype("object")
        )

    history[
        "decision_date"
    ] = pd.to_datetime(
        history["decision_date"],
        errors="coerce",
    )

    history[
        "horizon_days"
    ] = pd.to_numeric(
        history["horizon_days"],
        errors="coerce",
    )

    # Work from the earliest immutable record
    # if corrupted history ever contains a
    # duplicate decision/horizon pair.
    candidates = history.copy()

    candidates[
        "_recorded_at_sort"
    ] = pd.to_datetime(
        candidates["recorded_at"],
        errors="coerce",
        utc=True,
    )

    candidates = candidates.sort_values(
        "_recorded_at_sort",
        ascending=True,
    )

    seen: set[
        tuple[object, int]
    ] = set()

    narratives_missing = 0
    narratives_added = 0

    for index, row in (
        candidates.iterrows()
    ):
        if pd.isna(
            row["decision_date"]
        ):
            continue

        if pd.isna(
            row["horizon_days"]
        ):
            continue

        decision_date = (
            row[
                "decision_date"
            ].date()
        )

        horizon = int(
            row[
                "horizon_days"
            ]
        )

        identity = (
            decision_date,
            horizon,
        )

        if identity in seen:
            continue

        seen.add(
            identity
        )

        # If a narrative is already present,
        # never regenerate or overwrite it.
        if not _is_blank(
            row["llm_narrative"]
        ):
            continue

        narratives_missing += 1

        print()
        print(
            "Retrying stored narrative for "
            f"T-{horizon} forecast for "
            f"{decision_date}..."
        )

        try:
            explanation = (
                get_stored_forecast_explanation(
                    decision_date=decision_date,
                    horizon=horizon,
                )
            )

            if explanation is None:
                raise ValueError(
                    "Stored deterministic "
                    "explanation was not found."
                )

            result = (
                generate_forecast_narrative(
                    explanation
                )
            )

            generated_at = datetime.now(
                ZoneInfo(
                    "Australia/Sydney"
                )
            ).isoformat()

            history.at[
                index,
                "llm_narrative",
            ] = result[
                "narrative"
            ]

            history.at[
                index,
                "llm_model",
            ] = result[
                "model"
            ]

            history.at[
                index,
                "llm_generated_at",
            ] = generated_at

            history.at[
                index,
                "llm_prompt_version",
            ] = result[
                "prompt_version"
            ]

            narratives_added += 1

            print(
                "Stored missing LLM "
                "narrative."
            )

            print(
                f"LLM model: "
                f"{result['model']}"
            )

            print(
                "Prompt version: "
                f"{result['prompt_version']}"
            )

        except Exception as exc:
            # Narrative generation is optional.
            # Never fail or alter the genuine ML
            # forecast because Groq failed.
            print(
                "Narrative retry failed."
            )

            print(
                f"{type(exc).__name__}: "
                f"{exc}"
            )

    if narratives_added > 0:
        history.to_csv(
            LIVE_FORECASTS_PATH,
            index=False,
        )

    if narratives_missing == 0:
        print(
            "No stored forecasts are "
            "missing narratives."
        )

    print()
    print(
        "Narratives missing: "
        f"{narratives_missing}"
    )

    print(
        "Narratives added: "
        f"{narratives_added}"
    )

    return (
        narratives_missing,
        narratives_added,
    )


def main() -> None:
    retry_missing_narratives()


if __name__ == "__main__":
    main()