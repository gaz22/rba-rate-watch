from argparse import ArgumentParser
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
)
from mortgage_rate_watch.forecasting.explain import (
    build_prediction_explanation,
)
from mortgage_rate_watch.forecasting.explanation_history import (
    get_stored_forecast_explanation,
)
from mortgage_rate_watch.forecasting.narrative import (
    generate_forecast_narrative,
)
from mortgage_rate_watch.modeling.predict import (
    predict_meeting,
)


MARKET_MAX_AGE_DAYS = 7
LABOUR_MAX_AGE_DAYS = 45


HISTORY_COLUMNS = [
    # Forecast identity
    "decision_date",
    "forecast_date",
    "horizon_days",
    "recorded_at",

    # Prediction
    "prediction",
    "p_cut",
    "p_hold",
    "p_hike",

    # Existing source snapshot
    "cash_rate",
    "market_date",
    "bank_bill_90d_pct",
    "labour_release_date",
    "labour_reference_period",

    # Exact six model inputs
    "bank_bill_spread",
    "bank_bill_change_5d",
    "bank_bill_change_20d",
    "unemployment_rate_sa",
    "unemployment_change_1m",
    "unemployment_change_3m",

    # Model provenance
    "model_artifact",
    "model_sha256",

    # Deterministic explanation
    "runner_up",
    "prediction_probability",
    "runner_up_probability",
    "intercept_margin",
    "logit_margin",

    # Per-feature margins
    "margin_bank_bill_spread",
    "margin_bank_bill_change_5d",
    "margin_bank_bill_change_20d",
    "margin_unemployment_rate_sa",
    "margin_unemployment_change_1m",
    "margin_unemployment_change_3m",

    # Stored LLM narrative
    "llm_narrative",
    "llm_model",
    "llm_generated_at",
    "llm_prompt_version",

    # Outcome
    "actual",
]


DATE_COLUMNS = [
    "decision_date",
    "forecast_date",
    "recorded_at",
    "market_date",
    "labour_release_date",
    "labour_reference_period",
    "llm_generated_at",
]


def load_history() -> pd.DataFrame:
    if not LIVE_FORECASTS_PATH.exists():
        return pd.DataFrame(
            columns=HISTORY_COLUMNS
        )

    if (
        LIVE_FORECASTS_PATH
        .stat()
        .st_size
        == 0
    ):
        return pd.DataFrame(
            columns=HISTORY_COLUMNS
        )

    history = pd.read_csv(
        LIVE_FORECASTS_PATH
    )

    # Support older forecast-history schemas.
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
            history[column] = (
                pd.to_datetime(
                    history[column],
                    errors="coerce",
                )
            )

    return history


def _save_history(
    history: pd.DataFrame,
) -> None:
    LIVE_FORECASTS_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    history = history.reindex(
        columns=HISTORY_COLUMNS
    )

    history.to_csv(
        LIVE_FORECASTS_PATH,
        index=False,
    )


def _record_narrative(
    history: pd.DataFrame,
    decision_date: pd.Timestamp,
    horizon: int,
) -> pd.DataFrame:
    """
    Try to generate and persist the LLM
    narrative.

    Failure here must never invalidate or
    remove the genuine ML forecast.
    """

    try:
        stored_explanation = (
            get_stored_forecast_explanation(
                decision_date=(
                    decision_date.date()
                ),
                horizon=horizon,
            )
        )

        if stored_explanation is None:
            raise ValueError(
                "Stored explanation could "
                "not be loaded."
            )

        result = (
            generate_forecast_narrative(
                stored_explanation
            )
        )

        generated_at = datetime.now(
            ZoneInfo(
                "Australia/Sydney"
            )
        ).isoformat()

        history_dates = pd.to_datetime(
            history["decision_date"],
            errors="coerce",
        )

        history_horizons = pd.to_numeric(
            history["horizon_days"],
            errors="coerce",
        )

        mask = (
            (
                history_dates.dt.date
                == decision_date.date()
            )
            & (
                history_horizons
                == horizon
            )
        )

        history.loc[
            mask,
            "llm_narrative",
        ] = result["narrative"]

        history.loc[
            mask,
            "llm_model",
        ] = result["model"]

        history.loc[
            mask,
            "llm_generated_at",
        ] = generated_at

        history.loc[
            mask,
            "llm_prompt_version",
        ] = result[
            "prompt_version"
        ]

        _save_history(
            history
        )

        print(
            "Stored grounded LLM narrative."
        )
        print(
            f"LLM model: "
            f"{result['model']}"
        )
        print(
            f"Prompt version: "
            f"{result['prompt_version']}"
        )

    except Exception as exc:
        print()
        print(
            "Forecast was recorded, but "
            "the optional LLM narrative "
            "could not be generated."
        )
        print(
            f"Narrative error: "
            f"{type(exc).__name__}: {exc}"
        )

    return history


def record_forecast(
    decision_date: pd.Timestamp,
    horizon: int,
) -> bool:
    decision_date = pd.Timestamp(
        decision_date
    ).normalize()

    forecast_date = (
        decision_date
        - pd.Timedelta(
            days=horizon
        )
    )

    today = pd.Timestamp.now(
        tz="Australia/Sydney"
    ).date()

    # Genuine-live rule:
    # the forecast may only be permanently
    # recorded on its actual forecast date.
    if (
        forecast_date.date()
        != today
    ):
        print(
            f"Skipping T-{horizon} forecast "
            f"for {decision_date.date()}: "
            f"forecast date is "
            f"{forecast_date.date()}, "
            f"today is {today}."
        )
        return False

    history = load_history()

    # Prevent duplicate immutable records.
    if not history.empty:
        existing_dates = pd.to_datetime(
            history["decision_date"],
            errors="coerce",
        )

        existing_horizons = (
            pd.to_numeric(
                history["horizon_days"],
                errors="coerce",
            )
        )

        existing = (
            (
                existing_dates.dt.date
                == decision_date.date()
            )
            & (
                existing_horizons
                == horizon
            )
        )

        if existing.any():
            print(
                f"T-{horizon} forecast for "
                f"{decision_date.date()} "
                "already recorded."
            )
            return False

    # Ask predict_meeting for the exact
    # point-in-time features used by the model.
    forecast = predict_meeting(
        decision_date=decision_date,
        horizon=horizon,
        include_features=True,
    )

    row = forecast.iloc[0]

    # ---------------------------------------------------------
    # Freshness protection
    # ---------------------------------------------------------

    market_date = pd.Timestamp(
        row["market_date"]
    ).date()

    labour_release_date = (
        pd.Timestamp(
            row[
                "labour_release_date"
            ]
        ).date()
    )

    forecast_day = (
        forecast_date.date()
    )

    market_age_days = (
        forecast_day
        - market_date
    ).days

    labour_age_days = (
        forecast_day
        - labour_release_date
    ).days

    if (
        market_age_days
        > MARKET_MAX_AGE_DAYS
    ):
        print(
            "Forecast not recorded: "
            "market data is stale "
            f"({market_age_days} days old)."
        )
        return False

    if (
        labour_age_days
        > LABOUR_MAX_AGE_DAYS
    ):
        print(
            "Forecast not recorded: "
            "labour data is stale "
            f"({labour_age_days} days old)."
        )
        return False

    # ---------------------------------------------------------
    # Deterministic model explanation
    # ---------------------------------------------------------

    explanation = (
        build_prediction_explanation(
            row=row,
            horizon=horizon,
        )
    )

    feature_values = (
        explanation[
            "feature_values"
        ]
    )

    feature_margins = (
        explanation[
            "feature_margins"
        ]
    )

    recorded_at = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    )

    new_record = pd.DataFrame(
        [
            {
                # Identity
                "decision_date":
                    row[
                        "decision_date"
                    ],

                "forecast_date":
                    row[
                        "forecast_date"
                    ],

                "horizon_days":
                    int(
                        row[
                            "horizon_days"
                        ]
                    ),

                "recorded_at":
                    recorded_at.isoformat(),

                # Prediction
                "prediction":
                    row[
                        "prediction"
                    ],

                "p_cut":
                    float(
                        row[
                            "p_cut"
                        ]
                    ),

                "p_hold":
                    float(
                        row[
                            "p_hold"
                        ]
                    ),

                "p_hike":
                    float(
                        row[
                            "p_hike"
                        ]
                    ),

                # Source snapshot
                "cash_rate":
                    float(
                        row[
                            "cash_rate"
                        ]
                    ),

                "market_date":
                    row[
                        "market_date"
                    ],

                "bank_bill_90d_pct":
                    float(
                        row[
                            "bank_bill_90d_pct"
                        ]
                    ),

                "labour_release_date":
                    row[
                        "labour_release_date"
                    ],

                "labour_reference_period":
                    row[
                        "labour_reference_period"
                    ],

                # Exact model inputs
                "bank_bill_spread":
                    feature_values[
                        "bank_bill_spread"
                    ],

                "bank_bill_change_5d":
                    feature_values[
                        "bank_bill_change_5d"
                    ],

                "bank_bill_change_20d":
                    feature_values[
                        "bank_bill_change_20d"
                    ],

                "unemployment_rate_sa":
                    feature_values[
                        "unemployment_rate_sa"
                    ],

                "unemployment_change_1m":
                    feature_values[
                        "unemployment_change_1m"
                    ],

                "unemployment_change_3m":
                    feature_values[
                        "unemployment_change_3m"
                    ],

                # Model provenance
                "model_artifact":
                    explanation[
                        "model_artifact"
                    ],

                "model_sha256":
                    explanation[
                        "model_sha256"
                    ],

                # Explanation metadata
                "runner_up":
                    explanation[
                        "runner_up"
                    ],

                "prediction_probability":
                    explanation[
                        "prediction_probability"
                    ],

                "runner_up_probability":
                    explanation[
                        "runner_up_probability"
                    ],

                "intercept_margin":
                    explanation[
                        "intercept_margin"
                    ],

                "logit_margin":
                    explanation[
                        "logit_margin"
                    ],

                # Feature margins
                "margin_bank_bill_spread":
                    feature_margins[
                        "bank_bill_spread"
                    ],

                "margin_bank_bill_change_5d":
                    feature_margins[
                        "bank_bill_change_5d"
                    ],

                "margin_bank_bill_change_20d":
                    feature_margins[
                        "bank_bill_change_20d"
                    ],

                "margin_unemployment_rate_sa":
                    feature_margins[
                        "unemployment_rate_sa"
                    ],

                "margin_unemployment_change_1m":
                    feature_margins[
                        "unemployment_change_1m"
                    ],

                "margin_unemployment_change_3m":
                    feature_margins[
                        "unemployment_change_3m"
                    ],

                # LLM intentionally starts
                # blank until forecast is safely
                # written to disk.
                "llm_narrative":
                    pd.NA,

                "llm_model":
                    pd.NA,

                "llm_generated_at":
                    pd.NA,

                "llm_prompt_version":
                    pd.NA,

                # Outcome deliberately unknown.
                "actual":
                    "PENDING",
            }
        ],
        columns=HISTORY_COLUMNS,
    )

    updated = pd.concat(
        [
            history,
            new_record,
        ],
        ignore_index=True,
    )

    # ---------------------------------------------------------
    # IMPORTANT:
    # Save the genuine ML forecast BEFORE
    # attempting any external LLM request.
    # ---------------------------------------------------------

    _save_history(
        updated
    )

    print()
    print(
        f"Recorded genuine live "
        f"T-{horizon} forecast for "
        f"{decision_date.date()}."
    )

    print(
        f"Prediction: "
        f"{row['prediction']}"
    )

    print(
        f"CUT={row['p_cut']:.1%}, "
        f"HOLD={row['p_hold']:.1%}, "
        f"HIKE={row['p_hike']:.1%}"
    )

    print(
        f"Runner-up: "
        f"{explanation['runner_up']}"
    )

    print(
        f"Model: "
        f"{explanation['model_artifact']}"
    )

    print(
        "Model SHA256: "
        f"{explanation['model_sha256'][:12]}"
    )

    print(
        "Logit margin: "
        f"{explanation['logit_margin']:+.4f}"
    )

    # ---------------------------------------------------------
    # Optional LLM presentation layer
    # ---------------------------------------------------------

    _record_narrative(
        history=updated,
        decision_date=decision_date,
        horizon=horizon,
    )

    return True


def main() -> None:
    parser = ArgumentParser()

    parser.add_argument(
        "--decision-date",
        required=True,
        help=(
            "RBA decision date "
            "in YYYY-MM-DD format."
        ),
    )

    parser.add_argument(
        "--horizon",
        required=True,
        type=int,
        choices=[
            1,
            7,
        ],
    )

    args = parser.parse_args()

    record_forecast(
        decision_date=pd.Timestamp(
            args.decision_date
        ),
        horizon=args.horizon,
    )


if __name__ == "__main__":
    main()