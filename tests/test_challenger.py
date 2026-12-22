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
