import pandas as pd
import pytest

from mortgage_rate_watch.modeling.challenger import build_catboost, train_challenger
from mortgage_rate_watch.modeling.train import FEATURES


def sample(days):
    dates = pd.date_range("2024-01-01", periods=6, freq="MS")
    return pd.DataFrame(
        {
            "decision_date": dates,
            "forecast_date": dates - pd.Timedelta(days=days),
            "horizon_days": days,
            "decision": ["CUT", "HOLD", "HIKE"] * 2,
            **{feature: range(6) for feature in FEATURES},
        }
    )


@pytest.mark.parametrize("days", [1, 7])
def test_challenger_keeps_horizons_separate(tmp_path, days):
    pytest.importorskip("catboost")
    data = pd.concat([sample(1), sample(7)], ignore_index=True)
    path = train_challenger(data, days, tmp_path)
    model = build_catboost()
    model.load_model(str(path))
    assert model.feature_names_ == FEATURES
    assert set(model.classes_) == {"CUT", "HOLD", "HIKE"}
    metadata = model.get_metadata()
    assert metadata["horizon_days"] == str(days)
    assert metadata["meeting_count"] == "6"
    assert metadata["trained_through"] == "2024-06-01"


def test_invalid_dates_cannot_replace_challenger(tmp_path):
    data = sample(7)
    data.loc[0, "forecast_date"] = data.loc[0, "decision_date"]
    with pytest.raises(ValueError, match="Incorrect forecast dates"):
        train_challenger(data, 7, tmp_path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("days", [1, 7])
def test_same_day_shadow_is_separate_and_immutable(tmp_path, monkeypatch, days):
    pytest.importorskip("catboost")
    from mortgage_rate_watch.forecasting import record_challenger as shadow

    live = tmp_path / "live.csv"
    output = tmp_path / "shadow.csv"
    monkeypatch.setattr(shadow, "LIVE_FORECASTS_PATH", live)
    monkeypatch.setattr(shadow, "SHADOW_PATH", output)
    monkeypatch.setattr(shadow, "MODELS_DIR", tmp_path)
    now = pd.Timestamp.now(tz=shadow.SYDNEY)
    today = now.tz_localize(None).normalize()
    meeting = today + pd.Timedelta(days=days)
    assert not shadow.record_challenger(meeting, days)

    directory = tmp_path / "challengers"
    train_challenger(sample(days), days, directory)
    row = {
        "decision_date": meeting,
        "forecast_date": today,
        "recorded_at": now.isoformat(),
        "horizon_days": days,
        "actual": "PENDING",
        **dict.fromkeys(FEATURES, 1.5),
    }
    pd.DataFrame([row]).to_csv(live, index=False)
    original = live.read_bytes()
    assert shadow.record_challenger(meeting, days)
    saved = output.read_bytes()
    assert not shadow.record_challenger(meeting, days)
    assert output.read_bytes() == saved
    assert live.read_bytes() == original
    result = pd.read_csv(output).iloc[0]
    assert (result[FEATURES] == 1.5).all()
    model = build_catboost()
    model.load_model(str(directory / f"catboost_h{days}.cbm"))
    scores = model.predict_proba(pd.DataFrame([row])[FEATURES])[0]
    for label, score in zip(model.classes_, scores, strict=True):
        assert result[f"p_{label.lower()}"] == pytest.approx(score)
    assert result.prediction == model.classes_[scores.argmax()]


def test_no_backfill_or_resolved_forecasts(tmp_path, monkeypatch):
    from mortgage_rate_watch.forecasting import record_challenger as shadow

    live = tmp_path / "live.csv"
    output = tmp_path / "shadow.csv"
    monkeypatch.setattr(shadow, "LIVE_FORECASTS_PATH", live)
    monkeypatch.setattr(shadow, "SHADOW_PATH", output)
    now = pd.Timestamp.now(tz=shadow.SYDNEY)
    today = now.tz_localize(None).normalize()
    for offset, actual in [(-1, "PENDING"), (0, "HOLD")]:
        meeting = today + pd.Timedelta(days=7 + offset)
        pd.DataFrame(
            [
                {
                    "decision_date": meeting,
                    "forecast_date": today + pd.Timedelta(days=offset),
                    "recorded_at": (now + pd.Timedelta(days=offset)).isoformat(),
                    "horizon_days": 7,
                    "actual": actual,
                }
            ]
        ).to_csv(live, index=False)
        assert not shadow.record_challenger(meeting, 7)
    assert not output.exists()
