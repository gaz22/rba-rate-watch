from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
)
from fastapi.responses import JSONResponse

from pydantic import BaseModel

from starlette.exceptions import (
    HTTPException as StarletteHTTPException,
)

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
    MODELS_DIR,
    PROCESSED_DATA_DIR,
)

from mortgage_rate_watch.forecasting.explanation_history import (
    get_stored_forecast_explanation,
    get_stored_forecast_narrative,
)

from mortgage_rate_watch.forecasting.comparison import Comparison, compare_forecasts
from mortgage_rate_watch.forecasting.performance import (
    calculate_live_performance,
)

from mortgage_rate_watch.forecasting.schedule import (
    get_next_meeting,
)

from mortgage_rate_watch.modeling.predict import (
    SUPPORTED_HORIZONS,
    predict_meeting,
)

from mortgage_rate_watch.mortgage.calculator import (
    calculate_mortgage_impact,
)

from mortgage_rate_watch.analysis.historical_decision_history import (
    get_stored_historical_rationale,
    list_stored_historical_rationales,
)


MODEL_VERSION = "v0.5"

MARKET_MAX_AGE_DAYS = 7
LABOUR_MAX_AGE_DAYS = 45


RBA_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decisions.csv"
)

MARKET_PATH = (
    PROCESSED_DATA_DIR
    / "rba_market_rates_daily.csv"
)

LABOUR_PATH = (
    PROCESSED_DATA_DIR
    / "abs_labour_force_releases.csv"
)


app = FastAPI(
    title="Mortgage Rate Watch API",
    version="0.1.0",
    description=(
        "Point-in-time RBA cash-rate "
        "decision forecasting."
    ),
)


# ============================================================
# RESPONSE MODELS
# ============================================================


class HistoricalDecisionSummary(
    BaseModel
):
    announcement_date: date
    effective_date: date

    actual_decision: str
    new_cash_rate_pct: float

    release_number: str


class HistoricalDecisionsResponse(
    BaseModel
):
    count: int

    decisions: list[
        HistoricalDecisionSummary
    ]


class HistoricalDecisionRationaleResponse(
    BaseModel
):
    announcement_date: date
    effective_date: date

    actual_decision: str
    change_pct_points: float

    previous_cash_rate_pct: float
    new_cash_rate_pct: float

    release_number: str
    source_url: str
    source_sha256: str

    rba_rationale: str

    llm_model: str
    llm_prompt_version: str
    llm_generated_at: datetime


class ForecastSignal(
    BaseModel
):
    feature: str
    label: str
    unit: str

    value: float
    margin: float

    direction: str


class ForecastExplanationModel(
    BaseModel
):
    artifact: str
    sha256: str


class ForecastExplanationResponse(
    BaseModel
):
    decision_date: date
    forecast_date: date
    horizon_days: int
    recorded_at: datetime

    prediction: str
    runner_up: str

    prediction_probability: float
    runner_up_probability: float

    logit_margin: float

    signals: list[
        ForecastSignal
    ]

    model: ForecastExplanationModel


class ForecastNarrativeResponse(
    BaseModel
):
    decision_date: date
    forecast_date: date
    horizon_days: int

    prediction: str
    runner_up: str

    narrative: str

    llm_model: str
    llm_generated_at: datetime
    llm_prompt_version: str

    forecast_model_sha256: str


class NextMeetingResponse(
    BaseModel
):
    decision_date: date
    days_until_decision: int

    t7_forecast_date: date
    t1_forecast_date: date

    t7_status: str
    t1_status: str


class MortgageImpactResponse(
    BaseModel
):
    balance: float

    current_rate_pct: float
    new_rate_pct: float

    remaining_years: float

    current_monthly_payment: float
    new_monthly_payment: float

    monthly_change: float
    annual_change: float


class ForecastResponse(
    BaseModel
):
    decision_date: date
    forecast_date: date
    horizon_days: int

    prediction: str

    p_cut: float
    p_hold: float
    p_hike: float

    cash_rate: float

    market_date: date
    bank_bill_90d_pct: float

    labour_release_date: date
    labour_reference_period: date


class RBADataStatus(
    BaseModel
):
    latest_effective_date: date

    cash_rate_pct: float
    latest_decision: str

    age_days: int


class MarketDataStatus(
    BaseModel
):
    latest_market_date: date
    bank_bill_90d_pct: float

    age_days: int
    stale: bool
    max_age_days: int


class LabourDataStatus(
    BaseModel
):
    latest_release_date: date
    reference_period_end: date

    unemployment_rate_sa: float

    age_days: int
    stale: bool
    max_age_days: int


class ModelArtifactStatus(
    BaseModel
):
    horizon_days: int
    artifact: str
    available: bool


class DataStatusResponse(
    BaseModel
):
    status: str
    checked_at: datetime

    model_version: str

    rba: RBADataStatus
    market: MarketDataStatus
    labour: LabourDataStatus

    models: list[
        ModelArtifactStatus
    ]


class LiveForecastRecord(
    BaseModel
):
    decision_date: date
    forecast_date: date
    horizon_days: int

    recorded_at: datetime

    prediction: str

    p_cut: float
    p_hold: float
    p_hike: float

    cash_rate: float

    market_date: date
    bank_bill_90d_pct: float

    labour_release_date: date
    labour_reference_period: date

    actual: str


class ForecastHistoryResponse(
    BaseModel
):
    count: int

    forecasts: list[
        LiveForecastRecord
    ]


class HorizonPerformance(
    BaseModel
):
    horizon_days: int
    resolved_forecasts: int

    accuracy: float | None


class ForecastPerformanceResponse(
    BaseModel
):
    total_forecasts: int
    resolved_forecasts: int
    pending_forecasts: int

    overall_accuracy: float | None

    by_horizon: list[
        HorizonPerformance
    ]


# ============================================================
# ERROR HANDLING
# ============================================================


@app.exception_handler(
    StarletteHTTPException
)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
):
    """
    Preserve endpoint-specific HTTP errors
    while providing a useful response for
    genuinely unknown routes.
    """

    if (
        exc.status_code == 404
        and exc.detail == "Not Found"
    ):
        return JSONResponse(
            status_code=404,
            content={
                "detail":
                    "Route not found.",

                "path":
                    request.url.path,

                "docs":
                    "/docs",

                "available_endpoints": [
                    "/",
                    "/health",
                    "/data-status",
                    "/next-meeting",
                    "/forecast",
                    "/forecast-history",
                    "/forecast-performance",
                    "/forecast-comparison",
                    "/forecast-explanation",
                    "/forecast-narrative",
                    "/historical-decisions",
                    "/historical-decision-rationale",
                    "/mortgage/impact",
                    "/docs",
                ],
            },
        )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail":
                exc.detail,
        },
        headers=exc.headers,
    )


# ============================================================
# DATA STATUS
# ============================================================


def build_data_status(
) -> DataStatusResponse:
    now = datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    )

    today = now.date()

    rba = pd.read_csv(
        RBA_PATH,
        parse_dates=[
            "effective_date",
        ],
    ).sort_values(
        "effective_date"
    )

    market = pd.read_csv(
        MARKET_PATH,
        parse_dates=[
            "market_date",
        ],
    ).sort_values(
        "market_date"
    )

    labour = pd.read_csv(
        LABOUR_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    ).sort_values(
        "release_date"
    )

    if rba.empty:
        raise ValueError(
            "RBA decision data is empty."
        )

    if market.empty:
        raise ValueError(
            "Market data is empty."
        )

    if labour.empty:
        raise ValueError(
            "Labour data is empty."
        )

    latest_rba = (
        rba.iloc[-1]
    )

    latest_market = (
        market.iloc[-1]
    )

    latest_labour = (
        labour.iloc[-1]
    )

    rba_date = (
        latest_rba[
            "effective_date"
        ].date()
    )

    market_date = (
        latest_market[
            "market_date"
        ].date()
    )

    labour_release_date = (
        latest_labour[
            "release_date"
        ].date()
    )

    labour_reference_period = (
        latest_labour[
            "reference_period_end"
        ].date()
    )

    rba_age = (
        today
        - rba_date
    ).days

    market_age = (
        today
        - market_date
    ).days

    labour_age = (
        today
        - labour_release_date
    ).days

    market_stale = (
        market_age
        > MARKET_MAX_AGE_DAYS
    )

    labour_stale = (
        labour_age
        > LABOUR_MAX_AGE_DAYS
    )

    models = []

    for horizon in sorted(
        SUPPORTED_HORIZONS
    ):
        artifact = (
            f"rate_direction_v05_"
            f"h{horizon}.joblib"
        )

        model_path = (
            MODELS_DIR
            / artifact
        )

        models.append(
            ModelArtifactStatus(
                horizon_days=horizon,
                artifact=artifact,
                available=(
                    model_path.exists()
                ),
            )
        )

    models_available = all(
        model.available
        for model in models
    )

    if not models_available:
        overall_status = (
            "degraded"
        )

    elif (
        market_stale
        or labour_stale
    ):
        overall_status = (
            "stale"
        )

    else:
        overall_status = (
            "ok"
        )

    return DataStatusResponse(
        status=overall_status,
        checked_at=now,
        model_version=(
            MODEL_VERSION
        ),

        rba=RBADataStatus(
            latest_effective_date=(
                rba_date
            ),
            cash_rate_pct=float(
                latest_rba[
                    "cash_rate_target_pct"
                ]
            ),
            latest_decision=str(
                latest_rba[
                    "decision"
                ]
            ),
            age_days=rba_age,
        ),

        market=MarketDataStatus(
            latest_market_date=(
                market_date
            ),
            bank_bill_90d_pct=float(
                latest_market[
                    "bank_bill_90d_pct"
                ]
            ),
            age_days=market_age,
            stale=market_stale,
            max_age_days=(
                MARKET_MAX_AGE_DAYS
            ),
        ),

        labour=LabourDataStatus(
            latest_release_date=(
                labour_release_date
            ),
            reference_period_end=(
                labour_reference_period
            ),
            unemployment_rate_sa=float(
                latest_labour[
                    "unemployment_rate_sa"
                ]
            ),
            age_days=labour_age,
            stale=labour_stale,
            max_age_days=(
                LABOUR_MAX_AGE_DAYS
            ),
        ),

        models=models,
    )


# ============================================================
# LIVE FORECAST FRESHNESS
# ============================================================


def get_sydney_today(
) -> date:
    return datetime.now(
        ZoneInfo(
            "Australia/Sydney"
        )
    ).date()


def validate_live_forecast_freshness(
    *,
    decision_date: date,
    forecast_date: date,
    market_date: date,
    labour_release_date: date,
) -> None:
    """
    Historical forecast queries are allowed.

    Current/future meeting forecasts require
    sufficiently fresh market and labour data.
    """

    today = (
        get_sydney_today()
    )

    if (
        decision_date
        < today
    ):
        return

    market_age_days = (
        forecast_date
        - market_date
    ).days

    labour_age_days = (
        forecast_date
        - labour_release_date
    ).days

    stale_sources = []

    if (
        market_age_days
        > MARKET_MAX_AGE_DAYS
    ):
        stale_sources.append(
            {
                "source":
                    "market",

                "latest_date":
                    market_date.isoformat(),

                "age_days":
                    market_age_days,

                "max_age_days":
                    MARKET_MAX_AGE_DAYS,
            }
        )

    if (
        labour_age_days
        > LABOUR_MAX_AGE_DAYS
    ):
        stale_sources.append(
            {
                "source":
                    "labour",

                "latest_date":
                    labour_release_date.isoformat(),

                "age_days":
                    labour_age_days,

                "max_age_days":
                    LABOUR_MAX_AGE_DAYS,
            }
        )

    if stale_sources:
        raise HTTPException(
            status_code=503,
            detail={
                "message": (
                    "Live forecast unavailable "
                    "because required input "
                    "data is stale."
                ),

                "decision_date":
                    decision_date.isoformat(),

                "forecast_date":
                    forecast_date.isoformat(),

                "stale_sources":
                    stale_sources,
            },
        )


# ============================================================
# FORECAST HISTORY
# ============================================================


def load_live_forecast_history(
) -> ForecastHistoryResponse:
    if not (
        LIVE_FORECASTS_PATH.exists()
    ):
        return (
            ForecastHistoryResponse(
                count=0,
                forecasts=[],
            )
        )

    if (
        LIVE_FORECASTS_PATH
        .stat()
        .st_size
        == 0
    ):
        return (
            ForecastHistoryResponse(
                count=0,
                forecasts=[],
            )
        )

    history = pd.read_csv(
        LIVE_FORECASTS_PATH
    )

    if history.empty:
        return (
            ForecastHistoryResponse(
                count=0,
                forecasts=[],
            )
        )

    required_columns = {
        "decision_date",
        "forecast_date",
        "horizon_days",
        "recorded_at",
        "prediction",
        "p_cut",
        "p_hold",
        "p_hike",
        "cash_rate",
        "market_date",
        "bank_bill_90d_pct",
        "labour_release_date",
        "labour_reference_period",
        "actual",
    }

    missing_columns = (
        required_columns
        - set(
            history.columns
        )
    )

    if missing_columns:
        raise ValueError(
            "Forecast history is "
            "missing required columns: "
            f"{sorted(missing_columns)}"
        )

    history[
        "decision_date"
    ] = pd.to_datetime(
        history[
            "decision_date"
        ]
    )

    history[
        "forecast_date"
    ] = pd.to_datetime(
        history[
            "forecast_date"
        ]
    )

    history[
        "recorded_at"
    ] = pd.to_datetime(
        history[
            "recorded_at"
        ],
        utc=True,
    )

    history[
        "market_date"
    ] = pd.to_datetime(
        history[
            "market_date"
        ]
    )

    history[
        "labour_release_date"
    ] = pd.to_datetime(
        history[
            "labour_release_date"
        ]
    )

    history[
        "labour_reference_period"
    ] = pd.to_datetime(
        history[
            "labour_reference_period"
        ]
    )

    history = (
        history.sort_values(
            [
                "decision_date",
                "horizon_days",
            ],
            ascending=[
                False,
                False,
            ],
        )
    )

    forecasts = []

    for _, row in (
        history.iterrows()
    ):
        forecasts.append(
            LiveForecastRecord(
                decision_date=(
                    row[
                        "decision_date"
                    ].date()
                ),

                forecast_date=(
                    row[
                        "forecast_date"
                    ].date()
                ),

                horizon_days=int(
                    row[
                        "horizon_days"
                    ]
                ),

                recorded_at=(
                    row[
                        "recorded_at"
                    ].to_pydatetime()
                ),

                prediction=str(
                    row[
                        "prediction"
                    ]
                ),

                p_cut=float(
                    row[
                        "p_cut"
                    ]
                ),

                p_hold=float(
                    row[
                        "p_hold"
                    ]
                ),

                p_hike=float(
                    row[
                        "p_hike"
                    ]
                ),

                cash_rate=float(
                    row[
                        "cash_rate"
                    ]
                ),

                market_date=(
                    row[
                        "market_date"
                    ].date()
                ),

                bank_bill_90d_pct=float(
                    row[
                        "bank_bill_90d_pct"
                    ]
                ),

                labour_release_date=(
                    row[
                        "labour_release_date"
                    ].date()
                ),

                labour_reference_period=(
                    row[
                        "labour_reference_period"
                    ].date()
                ),

                actual=str(
                    row[
                        "actual"
                    ]
                ),
            )
        )

    return ForecastHistoryResponse(
        count=len(
            forecasts
        ),
        forecasts=forecasts,
    )


# ============================================================
# ROOT
# ============================================================


@app.get("/")
def root() -> dict:
    return {
        "name": (
            "RBA Mortgage Rate Watch"
        ),

        "status":
            "ok",

        "model_version":
            MODEL_VERSION,

        "endpoints": {
            "health":
                "/health",

            "data_status":
                "/data-status",

            "next_meeting":
                "/next-meeting",

            "forecast":
                "/forecast",

            "forecast_history":
                "/forecast-history",

            "forecast_comparison": "/forecast-comparison",
            "forecast_performance":
                "/forecast-performance",

            "forecast_explanation":
                "/forecast-explanation",

            "forecast_narrative":
                "/forecast-narrative",

            "historical_decisions":
                "/historical-decisions",

            "historical_decision_rationale": (
                "/historical-decision-rationale"
            ),

            "mortgage_impact":
                "/mortgage/impact",

            "docs":
                "/docs",
        },
    }


# ============================================================
# HEALTH
# ============================================================


@app.get("/health")
def health() -> dict:
    return {
        "status":
            "ok",

        "model_version":
            MODEL_VERSION,

        "supported_horizons":
            sorted(
                SUPPORTED_HORIZONS
            ),
    }


# ============================================================
# DATA STATUS ENDPOINT
# ============================================================


@app.get(
    "/data-status",
    response_model=(
        DataStatusResponse
    ),
)
def data_status(
) -> DataStatusResponse:
    try:
        return (
            build_data_status()
        )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Runtime data unavailable: "
                f"{exc}"
            ),
        ) from exc


# ============================================================
# NEXT MEETING
# ============================================================


@app.get(
    "/next-meeting",
    response_model=(
        NextMeetingResponse
    ),
)
def next_meeting(
) -> NextMeetingResponse:
    try:
        result = (
            get_next_meeting()
        )

        return (
            NextMeetingResponse(
                **result
            )
        )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "RBA meeting schedule "
                f"unavailable: {exc}"
            ),
        ) from exc


# ============================================================
# FORECAST HISTORY ENDPOINT
# ============================================================


@app.get(
    "/forecast-history",
    response_model=(
        ForecastHistoryResponse
    ),
)
def forecast_history(
) -> ForecastHistoryResponse:
    try:
        return (
            load_live_forecast_history()
        )

    except (
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Forecast history "
                f"unavailable: {exc}"
            ),
        ) from exc


# ============================================================
# FORECAST PERFORMANCE ENDPOINT
# ============================================================


@app.get("/forecast-comparison")
def forecast_comparison() -> Comparison:
    """Compare logistic regression and CatBoost on shared live forecasts only."""
    try:
        return compare_forecasts()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="Forecast comparison unavailable") from exc


@app.get(
    "/forecast-performance",
    response_model=(
        ForecastPerformanceResponse
    ),
)
def forecast_performance(
) -> ForecastPerformanceResponse:
    try:
        result = (
            calculate_live_performance()
        )

        return (
            ForecastPerformanceResponse(
                **result
            )
        )

    except (
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Forecast performance "
                f"unavailable: {exc}"
            ),
        ) from exc


# ============================================================
# MORTGAGE IMPACT
# ============================================================


@app.get(
    "/mortgage/impact",
    response_model=(
        MortgageImpactResponse
    ),
)
def mortgage_impact(
    balance: float,
    current_rate_pct: float,
    remaining_years: float,
    rate_change_pct_points: float,
) -> MortgageImpactResponse:
    try:
        result = (
            calculate_mortgage_impact(
                balance=balance,

                current_rate_pct=(
                    current_rate_pct
                ),

                remaining_years=(
                    remaining_years
                ),

                rate_change_pct_points=(
                    rate_change_pct_points
                ),
            )
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(
                exc
            ),
        ) from exc

    return MortgageImpactResponse(
        balance=
            result.balance,

        current_rate_pct=(
            result.current_rate_pct
        ),

        new_rate_pct=(
            result.new_rate_pct
        ),

        remaining_years=(
            result.remaining_years
        ),

        current_monthly_payment=(
            result.current_monthly_payment
        ),

        new_monthly_payment=(
            result.new_monthly_payment
        ),

        monthly_change=(
            result.monthly_change
        ),

        annual_change=(
            result.annual_change
        ),
    )


# ============================================================
# RBA FORECAST
# ============================================================


@app.get(
    "/forecast",
    response_model=(
        ForecastResponse
    ),
)
def forecast(
    decision_date: date,
    horizon: int,
) -> ForecastResponse:
    if (
        horizon
        not in SUPPORTED_HORIZONS
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported horizon "
                f"{horizon}. "
                f"Supported horizons: "
                f"{sorted(SUPPORTED_HORIZONS)}"
            ),
        )

    try:
        result = predict_meeting(
            pd.Timestamp(
                decision_date
            ),
            horizon,
        )

    except (
        ValueError,
        FileNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(
                exc
            ),
        ) from exc

    row = (
        result.iloc[0]
    )

    result_forecast_date = (
        pd.Timestamp(
            row[
                "forecast_date"
            ]
        ).date()
    )

    result_market_date = (
        pd.Timestamp(
            row[
                "market_date"
            ]
        ).date()
    )

    result_labour_release_date = (
        pd.Timestamp(
            row[
                "labour_release_date"
            ]
        ).date()
    )

    validate_live_forecast_freshness(
        decision_date=(
            decision_date
        ),

        forecast_date=(
            result_forecast_date
        ),

        market_date=(
            result_market_date
        ),

        labour_release_date=(
            result_labour_release_date
        ),
    )

    return ForecastResponse(
        decision_date=(
            pd.Timestamp(
                row[
                    "decision_date"
                ]
            ).date()
        ),

        forecast_date=(
            result_forecast_date
        ),

        horizon_days=int(
            row[
                "horizon_days"
            ]
        ),

        prediction=str(
            row[
                "prediction"
            ]
        ),

        p_cut=float(
            row[
                "p_cut"
            ]
        ),

        p_hold=float(
            row[
                "p_hold"
            ]
        ),

        p_hike=float(
            row[
                "p_hike"
            ]
        ),

        cash_rate=float(
            row[
                "cash_rate"
            ]
        ),

        market_date=(
            result_market_date
        ),

        bank_bill_90d_pct=float(
            row[
                "bank_bill_90d_pct"
            ]
        ),

        labour_release_date=(
            result_labour_release_date
        ),

        labour_reference_period=(
            pd.Timestamp(
                row[
                    "labour_reference_period"
                ]
            ).date()
        ),
    )


# ============================================================
# FORECAST EXPLANATION
# ============================================================


@app.get(
    "/forecast-explanation",
    response_model=(
        ForecastExplanationResponse
    ),
)
def forecast_explanation(
    decision_date: date,
    horizon: int,
) -> ForecastExplanationResponse:
    """
    Return the immutable deterministic
    explanation stored when the genuine live
    forecast was recorded.

    This endpoint does not rerun the model.
    """

    if (
        horizon
        not in SUPPORTED_HORIZONS
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported horizon "
                f"{horizon}. "
                f"Supported horizons: "
                f"{sorted(SUPPORTED_HORIZONS)}"
            ),
        )

    try:
        explanation = (
            get_stored_forecast_explanation(
                decision_date=(
                    decision_date
                ),
                horizon=horizon,
            )
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Stored forecast "
                "explanation is "
                f"unavailable: {exc}"
            ),
        ) from exc

    if (
        explanation is None
    ):
        raise HTTPException(
            status_code=404,
            detail=(
                "No genuine live "
                f"T-{horizon} forecast "
                "has been recorded for "
                f"{decision_date}."
            ),
        )

    return (
        ForecastExplanationResponse(
            **explanation
        )
    )


# ============================================================
# FORECAST NARRATIVE
# ============================================================


@app.get(
    "/forecast-narrative",
    response_model=(
        ForecastNarrativeResponse
    ),
)
def forecast_narrative(
    decision_date: date,
    horizon: int,
) -> ForecastNarrativeResponse:
    """
    Return the immutable LLM narrative stored
    with a genuine live forecast.

    This endpoint is read-only.

    It does NOT:
    - rerun the forecasting model
    - call Groq
    - regenerate the narrative
    - fetch external economic information
    """

    if (
        horizon
        not in SUPPORTED_HORIZONS
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported horizon "
                f"{horizon}. "
                f"Supported horizons: "
                f"{sorted(SUPPORTED_HORIZONS)}"
            ),
        )

    try:
        narrative = (
            get_stored_forecast_narrative(
                decision_date=(
                    decision_date
                ),
                horizon=horizon,
            )
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Stored forecast narrative "
                f"is unavailable: {exc}"
            ),
        ) from exc

    if narrative is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No genuine live "
                f"T-{horizon} forecast "
                "has been recorded for "
                f"{decision_date}."
            ),
        )

    return (
        ForecastNarrativeResponse(
            **narrative
        )
    )


# ============================================================
# HISTORICAL DECISIONS INDEX
# ============================================================


@app.get(
    "/historical-decisions",
    response_model=(
        HistoricalDecisionsResponse
    ),
)
def historical_decisions(
) -> HistoricalDecisionsResponse:
    """
    Return historical RBA decisions for which a
    current stored grounded rationale is available.

    This endpoint is read-only and never calls the
    language model.
    """

    try:
        decisions = (
            list_stored_historical_rationales()
        )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Historical RBA decision "
                f"index is unavailable: {exc}"
            ),
        ) from exc

    return (
        HistoricalDecisionsResponse(
            count=len(
                decisions
            ),
            decisions=decisions,
        )
    )


# ============================================================
# HISTORICAL DECISION RATIONALE
# ============================================================


@app.get(
    "/historical-decision-rationale",
    response_model=(
        HistoricalDecisionRationaleResponse
    ),
)
def historical_decision_rationale(
    announcement_date: date,
) -> HistoricalDecisionRationaleResponse:
    """
    Return one stored grounded explanation of
    the RBA's stated rationale for a historical
    monetary-policy decision.

    This endpoint is read-only and never calls
    the language model.
    """

    try:
        rationale = (
            get_stored_historical_rationale(
                announcement_date
            )
        )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        pd.errors.ParserError,
    ) as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Historical RBA rationale "
                f"is unavailable: {exc}"
            ),
        ) from exc

    if rationale is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No stored historical RBA "
                "rationale is available for "
                f"{announcement_date}."
            ),
        )

    return (
        HistoricalDecisionRationaleResponse(
            **rationale
        )
    )