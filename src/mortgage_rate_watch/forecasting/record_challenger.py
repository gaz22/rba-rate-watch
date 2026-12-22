"""Record a shadow prediction only alongside today's genuine production forecast."""

import hashlib
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from mortgage_rate_watch.config import FORECASTS_DIR, LIVE_FORECASTS_PATH, MODELS_DIR
from mortgage_rate_watch.modeling.challenger import build_catboost
from mortgage_rate_watch.modeling.train import FEATURES
from mortgage_rate_watch.modeling.train_horizons import SUPPORTED_HORIZONS

SHADOW_PATH = FORECASTS_DIR / "challenger_forecasts.csv"
SYDNEY = "Australia/Sydney"


def _matching_rows(path: Path, meeting: date, horizon: int) -> pd.DataFrame:
    if not path.exists() or not path.stat().st_size:
        return pd.DataFrame()
    data = pd.read_csv(path, float_precision="round_trip")
    dates = pd.to_datetime(data.decision_date, format="mixed").dt.date
    return data.loc[(dates == meeting) & (data.horizon_days == horizon)]


def record_challenger(decision_date: pd.Timestamp, horizon: int) -> bool:
    if horizon not in SUPPORTED_HORIZONS:
        raise ValueError(f"Unsupported horizon: {horizon}")
    meeting = decision_date.date()
    today = pd.Timestamp.now(tz=SYDNEY).date()
    if (meeting - today).days != horizon:
        return False
    if not _matching_rows(SHADOW_PATH, meeting, horizon).empty:
        return False

    champion = _matching_rows(LIVE_FORECASTS_PATH, meeting, horizon)
    if champion.empty:
        return False
    if len(champion) != 1:
        raise ValueError("Ambiguous production forecast")
    row = champion.iloc[0]
    if (
        row.actual != "PENDING"
        or pd.Timestamp(row.forecast_date).date() != today
        or pd.Timestamp(row.recorded_at).tz_convert(SYDNEY).date() != today
    ):
        return False

    path = MODELS_DIR / "challengers" / f"catboost_h{horizon}.cbm"
    model = build_catboost()
    model.load_model(str(path))
    meta = model.get_metadata()
    if meta["horizon_days"] != str(horizon) or date.fromisoformat(meta["trained_through"]) >= today:
        raise ValueError("Challenger horizon or training cutoff is invalid")

    features = champion[FEATURES]
    if model.feature_names_ != FEATURES or not np.isfinite(features.to_numpy(dtype=float)).all():
        raise ValueError("Invalid challenger features")
    scores = model.predict_proba(features)[0]
    probabilities = dict(zip(model.classes_, scores, strict=True))
    if set(probabilities) != {"CUT", "HOLD", "HIKE"} or not np.isclose(scores.sum(), 1):
        raise ValueError("Invalid challenger probabilities")

    now = pd.Timestamp.now(tz=SYDNEY)
    if now.date() != today:
        return False
    result = {
        "decision_date": meeting.isoformat(),
        "forecast_date": today.isoformat(),
        "horizon_days": horizon,
        "recorded_at": now.isoformat(),
        "prediction": max(probabilities, key=probabilities.get),
        **{f"p_{label.lower()}": probabilities[label] for label in ("CUT", "HOLD", "HIKE")},
        **features.iloc[0].to_dict(),
        "model_artifact": path.name,
        "model_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "trained_through": meta["trained_through"],
        "champion_recorded_at": row.recorded_at,
    }
    pd.DataFrame([result]).to_csv(
        SHADOW_PATH,
        index=False,
        mode="a",
        header=not SHADOW_PATH.exists() or not SHADOW_PATH.stat().st_size,
    )
    return True
