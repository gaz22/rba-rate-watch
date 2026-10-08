from __future__ import annotations

from datetime import date

import pandas as pd
from pandas.errors import EmptyDataError

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
)


FEATURE_SPECS = [
    {
        "feature": "bank_bill_spread",
        "label": (
            "90-day bill spread vs cash rate"
        ),
        "unit": "percentage_points",
        "margin_column":
            "margin_bank_bill_spread",
    },
    {
        "feature": "bank_bill_change_5d",
        "label": (
            "90-day bill 5-day change"
        ),
        "unit": "percentage_points",
        "margin_column":
            "margin_bank_bill_change_5d",
    },
    {
        "feature": "bank_bill_change_20d",
        "label": (
            "90-day bill 20-day change"
        ),
        "unit": "percentage_points",
        "margin_column":
            "margin_bank_bill_change_20d",
    },
    {
        "feature": "unemployment_rate_sa",
        "label": "Unemployment rate",
        "unit": "percent",
        "margin_column":
            "margin_unemployment_rate_sa",
    },
    {
        "feature": "unemployment_change_1m",
        "label": (
            "Unemployment 1-month change"
        ),
        "unit": "percentage_points",
        "margin_column":
            "margin_unemployment_change_1m",
    },
    {
        "feature": "unemployment_change_3m",
        "label": (
            "Unemployment 3-month change"
        ),
        "unit": "percentage_points",
        "margin_column":
            "margin_unemployment_change_3m",
    },
]


REQUIRED_COLUMNS = {
    "decision_date",
    "forecast_date",
    "horizon_days",
    "recorded_at",
    "prediction",
    "runner_up",
    "prediction_probability",
    "runner_up_probability",
    "logit_margin",
    "model_artifact",
    "model_sha256",
}

for spec in FEATURE_SPECS:
    REQUIRED_COLUMNS.add(
        spec["feature"]
    )
    REQUIRED_COLUMNS.add(
        spec["margin_column"]
    )


NARRATIVE_COLUMNS = {
    "llm_narrative",
    "llm_model",
    "llm_generated_at",
    "llm_prompt_version",
}


def _load_history() -> pd.DataFrame:
    if not LIVE_FORECASTS_PATH.exists():
        return pd.DataFrame()

    if (
        LIVE_FORECASTS_PATH
        .stat()
        .st_size
        == 0
    ):
        return pd.DataFrame()

    try:
        history = pd.read_csv(
            LIVE_FORECASTS_PATH
        )
    except EmptyDataError:
        return pd.DataFrame()

    return history


def _matching_forecasts(
    history: pd.DataFrame,
    decision_date: date,
    horizon: int,
) -> pd.DataFrame:
    history = history.copy()

    history[
        "decision_date"
    ] = pd.to_datetime(
        history["decision_date"],
        errors="coerce",
    )

    history[
        "forecast_date"
    ] = pd.to_datetime(
        history["forecast_date"],
        errors="coerce",
    )

    history[
        "horizon_days"
    ] = pd.to_numeric(
        history["horizon_days"],
        errors="coerce",
    )

    match = history[
        (
            history[
                "decision_date"
            ].dt.date
            == decision_date
        )
        & (
            history[
                "horizon_days"
            ]
            == horizon
        )
    ].copy()

    if (
        not match.empty
        and "recorded_at"
        in match.columns
    ):
        match = match.sort_values(
            "recorded_at",
            ascending=True,
        )

    return match


def _direction(
    margin: float,
) -> str:
    if margin > 0:
        return "supports_prediction"

    if margin < 0:
        return "pushes_against_prediction"

    return "neutral"


def _missing_or_blank(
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


def get_stored_forecast_explanation(
    decision_date: date,
    horizon: int,
) -> dict | None:
    """
    Return the immutable explanation stored
    with a genuine live forecast.

    This deliberately does NOT rerun the
    forecasting model.
    """

    history = _load_history()

    if history.empty:
        return None

    missing_columns = (
        REQUIRED_COLUMNS
        - set(history.columns)
    )

    if missing_columns:
        raise ValueError(
            "Live forecast history is "
            "missing explanation columns: "
            f"{sorted(missing_columns)}"
        )

    match = _matching_forecasts(
        history=history,
        decision_date=decision_date,
        horizon=horizon,
    )

    if match.empty:
        return None

    row = match.iloc[0]

    explanation_columns = [
        "prediction",
        "runner_up",
        "prediction_probability",
        "runner_up_probability",
        "logit_margin",
        "model_artifact",
        "model_sha256",
    ]

    for spec in FEATURE_SPECS:
        explanation_columns.extend(
            [
                spec["feature"],
                spec["margin_column"],
            ]
        )

    missing_values = [
        column
        for column
        in explanation_columns
        if _missing_or_blank(
            row[column]
        )
    ]

    if missing_values:
        raise ValueError(
            "Stored forecast does not "
            "contain a complete explanation: "
            f"{missing_values}"
        )

    signals = []

    for spec in FEATURE_SPECS:
        value = float(
            row[
                spec["feature"]
            ]
        )

        margin = float(
            row[
                spec["margin_column"]
            ]
        )

        signals.append(
            {
                "feature":
                    spec["feature"],

                "label":
                    spec["label"],

                "unit":
                    spec["unit"],

                "value":
                    value,

                "margin":
                    margin,

                "direction":
                    _direction(
                        margin
                    ),
            }
        )

    signals.sort(
        key=lambda signal: abs(
            signal["margin"]
        ),
        reverse=True,
    )

    return {
        "decision_date":
            row[
                "decision_date"
            ].date(),

        "forecast_date":
            row[
                "forecast_date"
            ].date(),

        "horizon_days":
            int(
                row[
                    "horizon_days"
                ]
            ),

        "recorded_at":
            str(
                row[
                    "recorded_at"
                ]
            ),

        "prediction":
            str(
                row[
                    "prediction"
                ]
            ),

        "runner_up":
            str(
                row[
                    "runner_up"
                ]
            ),

        "prediction_probability":
            float(
                row[
                    "prediction_probability"
                ]
            ),

        "runner_up_probability":
            float(
                row[
                    "runner_up_probability"
                ]
            ),

        "logit_margin":
            float(
                row[
                    "logit_margin"
                ]
            ),

        "signals":
            signals,

        "model": {
            "artifact":
                str(
                    row[
                        "model_artifact"
                    ]
                ),

            "sha256":
                str(
                    row[
                        "model_sha256"
                    ]
                ),
        },
    }


def get_stored_forecast_narrative(
    decision_date: date,
    horizon: int,
) -> dict | None:
    """
    Return the LLM narrative stored with a
    genuine live forecast.

    This function never calls an LLM.

    None means that no genuine live forecast
    exists for the requested meeting/horizon.

    A ValueError means a forecast exists but
    its stored narrative is unavailable or
    incomplete.
    """

    history = _load_history()

    if history.empty:
        return None

    identity_columns = {
        "decision_date",
        "forecast_date",
        "horizon_days",
        "prediction",
        "runner_up",
        "model_sha256",
    }

    missing_identity = (
        identity_columns
        - set(history.columns)
    )

    if missing_identity:
        raise ValueError(
            "Live forecast history is "
            "missing required columns: "
            f"{sorted(missing_identity)}"
        )

    match = _matching_forecasts(
        history=history,
        decision_date=decision_date,
        horizon=horizon,
    )

    if match.empty:
        return None

    missing_columns = (
        NARRATIVE_COLUMNS
        - set(history.columns)
    )

    if missing_columns:
        raise ValueError(
            "Stored live forecast does not "
            "support LLM narratives: "
            f"{sorted(missing_columns)}"
        )

    row = match.iloc[0]

    missing_values = [
        column
        for column
        in sorted(
            NARRATIVE_COLUMNS
        )
        if _missing_or_blank(
            row[column]
        )
    ]

    if missing_values:
        raise ValueError(
            "A genuine live forecast exists, "
            "but its stored LLM narrative is "
            "not available: "
            f"{missing_values}"
        )

    return {
        "decision_date":
            row[
                "decision_date"
            ].date(),

        "forecast_date":
            row[
                "forecast_date"
            ].date(),

        "horizon_days":
            int(
                row[
                    "horizon_days"
                ]
            ),

        "prediction":
            str(
                row[
                    "prediction"
                ]
            ),

        "runner_up":
            str(
                row[
                    "runner_up"
                ]
            ),

        "narrative":
            str(
                row[
                    "llm_narrative"
                ]
            ),

        "llm_model":
            str(
                row[
                    "llm_model"
                ]
            ),

        "llm_generated_at":
            str(
                row[
                    "llm_generated_at"
                ]
            ),

        "llm_prompt_version":
            str(
                row[
                    "llm_prompt_version"
                ]
            ),

        "forecast_model_sha256":
            str(
                row[
                    "model_sha256"
                ]
            ),
    }