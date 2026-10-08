from fastapi.testclient import TestClient

from mortgage_rate_watch.api.app import app

from datetime import date

import pytest

from mortgage_rate_watch.api.app import (
    validate_live_forecast_freshness,
)

from fastapi import HTTPException

client = TestClient(app)

def test_historical_forecast_ignores_current_freshness() -> None:
    validate_live_forecast_freshness(
        decision_date=date(
            2022, 5, 3
        ),
        forecast_date=date(
            2022, 4, 26
        ),
        market_date=date(
            2022, 1, 1
        ),
        labour_release_date=date(
            2022, 1, 1
        ),
    )


def test_live_forecast_accepts_fresh_data(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "mortgage_rate_watch.api.app."
        "get_sydney_today",
        lambda: date(
            2026, 11, 1
        ),
    )

    validate_live_forecast_freshness(
        decision_date=date(
            2026, 11, 3
        ),
        forecast_date=date(
            2026, 11, 2
        ),
        market_date=date(
            2026, 10, 30
        ),
        labour_release_date=date(
            2026, 10, 15
        ),
    )


def test_live_forecast_rejects_stale_market(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "mortgage_rate_watch.api.app."
        "get_sydney_today",
        lambda: date(
            2026, 11, 1
        ),
    )

    with pytest.raises(
        HTTPException
    ) as exc_info:
        validate_live_forecast_freshness(
            decision_date=date(
                2026, 11, 3
            ),
            forecast_date=date(
                2026, 11, 2
            ),
            market_date=date(
                2026, 10, 10
            ),
            labour_release_date=date(
                2026, 10, 15
            ),
        )

    assert (
        exc_info.value.status_code
        == 503
    )

    assert (
        exc_info.value.detail[
            "stale_sources"
        ][0]["source"]
        == "market"
    )

def test_health() -> None:
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["model_version"] == "v0.5"
    assert data["supported_horizons"] == [1, 7]


def test_historical_forecast() -> None:
    response = client.get(
        "/forecast",
        params={
            "decision_date": "2022-05-03",
            "horizon": 7,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["decision_date"] == "2022-05-03"
    assert data["forecast_date"] == "2022-04-26"
    assert data["horizon_days"] == 7

    assert data["prediction"] in {
        "CUT",
        "HOLD",
        "HIKE",
    }

    assert 0 <= data["p_cut"] <= 1
    assert 0 <= data["p_hold"] <= 1
    assert 0 <= data["p_hike"] <= 1

    probability_sum = (
        data["p_cut"]
        + data["p_hold"]
        + data["p_hike"]
    )

    assert abs(
        probability_sum - 1.0
    ) < 1e-6


def test_unsupported_horizon() -> None:
    response = client.get(
        "/forecast",
        params={
            "decision_date": "2022-05-03",
            "horizon": 14,
        },
    )

    assert response.status_code == 400

    assert (
        "Unsupported horizon"
        in response.json()["detail"]
    )
    
def test_mortgage_impact() -> None:
    response = client.get(
        "/mortgage/impact",
        params={
            "balance": 500_000,
            "current_rate_pct": 6.0,
            "remaining_years": 25,
            "rate_change_pct_points": 0.25,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["balance"] == 500_000
    assert data["current_rate_pct"] == 6.0
    assert data["new_rate_pct"] == 6.25
    assert data["new_monthly_payment"] > (
        data["current_monthly_payment"]
    )
    assert data["monthly_change"] > 0
    assert data["annual_change"] > 0


def test_mortgage_impact_invalid_balance() -> None:
    response = client.get(
        "/mortgage/impact",
        params={
            "balance": 0,
            "current_rate_pct": 6.0,
            "remaining_years": 25,
            "rate_change_pct_points": 0.25,
        },
    )

    assert response.status_code == 400
    
def test_root() -> None:
    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert (
        data["name"]
        == "RBA Mortgage Rate Watch"
    )

    assert data["status"] == "ok"
    assert data["model_version"] == "v0.5"

    assert (
        data["endpoints"]["data_status"]
        == "/data-status"
    )


def test_data_status() -> None:
    response = client.get(
        "/data-status"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] in {
        "ok",
        "stale",
        "degraded",
    }

    assert (
        data["model_version"]
        == "v0.5"
    )

    assert "rba" in data
    assert "market" in data
    assert "labour" in data
    assert "models" in data

    assert len(
        data["models"]
    ) == 2

    assert all(
        "available" in model
        for model in data["models"]
    )


def test_not_found() -> None:
    response = client.get(
        "/this-route-does-not-exist"
    )

    assert response.status_code == 404

    data = response.json()

    assert (
        data["detail"]
        == "Route not found."
    )

    assert (
        data["path"]
        == "/this-route-does-not-exist"
    )

    assert data["docs"] == "/docs"
    
def test_forecast_history() -> None:
    response = client.get(
        "/forecast-history"
    )

    assert response.status_code == 200

    data = response.json()

    assert "count" in data
    assert "forecasts" in data

    assert isinstance(
        data["forecasts"],
        list,
    )

    assert data["count"] == len(
        data["forecasts"]
    )
    
def test_forecast_history_empty_or_valid() -> None:
    response = client.get(
        "/forecast-history"
    )

    data = response.json()

    if data["count"] == 0:
        assert data["forecasts"] == []

    else:
        first = data["forecasts"][0]

        assert first["horizon_days"] in [
            1,
            7,
        ]

        assert first["prediction"] in [
            "CUT",
            "HOLD",
            "HIKE",
        ]
        
def test_forecast_performance() -> None:
    response = client.get(
        "/forecast-performance"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_forecasts"] >= 0
    assert data["resolved_forecasts"] >= 0
    assert data["pending_forecasts"] >= 0

    assert (
        data["resolved_forecasts"]
        + data["pending_forecasts"]
        <= data["total_forecasts"]
    )

    assert len(
        data["by_horizon"]
    ) == 2
    
def test_next_meeting() -> None:
    response = client.get(
        "/next-meeting"
    )

    assert response.status_code == 200

    data = response.json()

    assert "decision_date" in data
    assert "days_until_decision" in data

    assert "t7_forecast_date" in data
    assert "t1_forecast_date" in data

    assert data["t7_status"] in {
        "upcoming",
        "due",
        "recorded",
    }

    assert data["t1_status"] in {
        "upcoming",
        "due",
        "recorded",
    }