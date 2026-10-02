from fastapi.testclient import TestClient

from mortgage_rate_watch.api.app import app


client = TestClient(app)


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