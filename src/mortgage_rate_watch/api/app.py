from datetime import date

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from mortgage_rate_watch.modeling.predict import (
    SUPPORTED_HORIZONS,
    predict_meeting,
)

from mortgage_rate_watch.mortgage.calculator import (
    calculate_mortgage_impact,
)

app = FastAPI(
    title="Mortgage Rate Watch API",
    version="0.1.0",
    description=(
        "Point-in-time RBA cash-rate "
        "decision forecasting."
    ),
)

class MortgageImpactResponse(BaseModel):
    balance: float
    current_rate_pct: float
    new_rate_pct: float
    remaining_years: float

    current_monthly_payment: float
    new_monthly_payment: float
    monthly_change: float
    annual_change: float

class ForecastResponse(BaseModel):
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


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_version": "v0.5",
        "supported_horizons": sorted(
            SUPPORTED_HORIZONS
        ),
    }

@app.get(
    "/mortgage/impact",
    response_model=MortgageImpactResponse,
)
def mortgage_impact(
    balance: float,
    current_rate_pct: float,
    remaining_years: float,
    rate_change_pct_points: float,
) -> MortgageImpactResponse:
    try:
        result = calculate_mortgage_impact(
            balance=balance,
            current_rate_pct=current_rate_pct,
            remaining_years=remaining_years,
            rate_change_pct_points=rate_change_pct_points,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return MortgageImpactResponse(
        balance=result.balance,
        current_rate_pct=result.current_rate_pct,
        new_rate_pct=result.new_rate_pct,
        remaining_years=result.remaining_years,
        current_monthly_payment=result.current_monthly_payment,
        new_monthly_payment=result.new_monthly_payment,
        monthly_change=result.monthly_change,
        annual_change=result.annual_change,
    )

@app.get(
    "/forecast",
    response_model=ForecastResponse,
)
def forecast(
    decision_date: date,
    horizon: int,
) -> ForecastResponse:
    if horizon not in SUPPORTED_HORIZONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported horizon {horizon}. "
                f"Supported horizons: "
                f"{sorted(SUPPORTED_HORIZONS)}"
            ),
        )

    try:
        result = predict_meeting(
            pd.Timestamp(decision_date),
            horizon,
        )
    except (
        ValueError,
        FileNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    row = result.iloc[0]

    return ForecastResponse(
        decision_date=row[
            "decision_date"
        ],
        forecast_date=row[
            "forecast_date"
        ],
        horizon_days=int(
            row["horizon_days"]
        ),
        prediction=row["prediction"],
        p_cut=float(row["p_cut"]),
        p_hold=float(row["p_hold"]),
        p_hike=float(row["p_hike"]),
        cash_rate=float(
            row["cash_rate"]
        ),
        market_date=pd.Timestamp(
            row["market_date"]
        ).date(),
        bank_bill_90d_pct=float(
            row["bank_bill_90d_pct"]
        ),
        labour_release_date=pd.Timestamp(
            row["labour_release_date"]
        ).date(),
        labour_reference_period=pd.Timestamp(
            row["labour_reference_period"]
        ).date(),
    )
    
    