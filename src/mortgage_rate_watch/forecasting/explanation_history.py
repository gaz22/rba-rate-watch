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


def _load_history() -> pd.DataFrame:
    if not LIVE_FORECASTS_PATH.exists():
        return pd.DataFrame()

    if LIVE_FORECASTS_PATH.stat().st_size == 0:
        return pd.DataFrame()

    try:
        history = pd.read_csv(
            LIVE_FORECASTS_PATH
        )
    except EmptyDataError:
        return pd.DataFrame()

    return history


def _direction(
    margin: float,
) -> str:
    if margin > 0:
        return "supports_prediction"

    if margin < 0:
        return "pushes_against_prediction"

    return "neutral"


def get_stored_forecast_explanation(
    decision_date: date,
    horizon: int,
) -> dict | None:
    """
    Return the immutable explanation stored
    with a genuine live forecast.

    This function deliberately does NOT
    run the model again.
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

    if match.empty:
        return None

    # Duplicate rows should never exist,
    # but if corrupted history contains more
    # than one, prefer the earliest immutable
    # record rather than a later replacement.
    if "recorded_at" in match.columns:
        match = match.sort_values(
            "recorded_at",
            ascending=True,
        )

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
        if pd.isna(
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

    # Strongest local effects first.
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