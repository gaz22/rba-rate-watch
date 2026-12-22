import pytest
from fastapi.testclient import TestClient

from mortgage_rate_watch.api.app import app
from mortgage_rate_watch.forecasting import comparison, resolve_outcomes

client = TestClient(app)


@pytest.fixture
def logs(tmp_path, monkeypatch):
    live = tmp_path / "live.csv"
    shadow = tmp_path / "shadow.csv"
    monkeypatch.setattr(comparison, "LIVE_FORECASTS_PATH", live)
    monkeypatch.setattr(comparison, "SHADOW_PATH", shadow)
    monkeypatch.setattr(resolve_outcomes, "LIVE_FORECASTS_PATH", live)
    monkeypatch.setattr(resolve_outcomes, "RBA_PATH", tmp_path / "rates.csv")
    live.write_text(
        "decision_date,forecast_date,horizon_days,recorded_at,prediction,actual\n"
        "2026-11-03,2026-10-27,7,2026-10-27T10:00:00+11:00,HIKE,HIKE\n"
        "2026-12-08 00:00:00,2026-12-01,7,2026-12-01T10:00:00+11:00,CUT,PENDING\n"
        "2026-12-08,2026-12-07,1,2026-12-07T10:00:00+11:00,HOLD,PENDING\n"
    )
    return live, shadow


def test_empty_comparison_excludes_champion_only_history(logs):
    response = client.get("/forecast-comparison")
    assert response.status_code == 200
    assert response.json()["forecasts"] == []
    assert response.json()["overall"]["champion_accuracy"] is None


def test_shared_outcome_updates_both_scores_without_writing_shadow(logs):
    live, shadow = logs
    shadow.write_text(
        "decision_date,forecast_date,horizon_days,champion_recorded_at,prediction\n"
        "2026-12-08,2026-12-01,7,2026-12-01T10:00:00+11:00,HOLD\n"
        "2026-12-08,2026-12-07,1,2026-12-07T10:00:00+11:00,HIKE\n"
    )
    original = shadow.read_bytes()
    pending = client.get("/forecast-comparison").json()
    assert pending["overall"] == {
        "paired": 2,
        "resolved": 0,
        "champion_accuracy": None,
        "challenger_accuracy": None,
    }
    assert all(p["actual"] is None for p in pending["forecasts"])
    resolve_outcomes.RBA_PATH.write_text("effective_date,decision\n2026-12-09,HOLD\n")
    assert resolve_outcomes.resolve_outcomes() == 2
    saved = live.read_bytes()
    result = client.get("/forecast-comparison").json()
    assert result["overall"] == {
        "paired": 2,
        "resolved": 2,
        "champion_accuracy": 0.5,
        "challenger_accuracy": 0.5,
    }
    assert result["by_horizon"]["1"]["champion_accuracy"] == 1
    assert result["by_horizon"]["7"]["challenger_accuracy"] == 1
    assert live.read_bytes() == saved and shadow.read_bytes() == original


def test_mismatched_production_reference_is_rejected(logs):
    _, shadow = logs
    shadow.write_text(
        "decision_date,forecast_date,horizon_days,champion_recorded_at,prediction\n"
        "2026-12-08,2026-12-01,7,2026-12-01T11:00:00+11:00,HOLD\n"
    )
    assert client.get("/forecast-comparison").status_code == 503
