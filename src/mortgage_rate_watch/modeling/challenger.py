"""Train offline CatBoost challengers from the same snapshots as the live models."""

from pathlib import Path

import numpy as np
import pandas as pd

from mortgage_rate_watch.config import MODELS_DIR
from mortgage_rate_watch.modeling.train import FEATURES
from mortgage_rate_watch.modeling.train_horizons import SUPPORTED_HORIZONS, load_data


def build_catboost(*, metadata=None):
    from catboost import CatBoostClassifier

    return CatBoostClassifier(
        iterations=100,
        depth=3,
        random_seed=42,
        verbose=False,
        allow_writing_files=False,
        thread_count=1,
        metadata=metadata,
    )


def train_challenger(data: pd.DataFrame, days: int, directory: Path) -> Path:
    if days not in SUPPORTED_HORIZONS:
        raise ValueError(f"Unsupported horizon: {days}")
    rows = data.loc[data.horizon_days == days].sort_values("decision_date")
    if rows.empty or rows.decision_date.duplicated().any():
        raise ValueError(f"Expected unique meetings for T-{days}")
    if rows[["decision_date", "forecast_date", *FEATURES]].isna().any().any():
        raise ValueError(f"Missing dates or features for T-{days}")
    if not (rows.decision_date - rows.forecast_date == pd.Timedelta(days=days)).all():
        raise ValueError(f"Incorrect forecast dates for T-{days}")
    if set(rows.decision) != {"CUT", "HIKE", "HOLD"}:
        raise ValueError("Training requires all three decision classes")

    model = build_catboost(
        metadata={
            "horizon_days": str(days),
            "trained_through": rows.decision_date.max().date().isoformat(),
            "meeting_count": str(len(rows)),
        }
    )
    features = rows[FEATURES]
    model.fit(features, rows.decision)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"catboost_h{days}.cbm"
    temporary = path.with_suffix(".cbm.tmp")
    try:
        model.save_model(str(temporary))
        restored = build_catboost()
        restored.load_model(str(temporary))
        np.testing.assert_array_equal(restored.classes_, model.classes_)
        np.testing.assert_allclose(restored.predict_proba(features), model.predict_proba(features))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


if __name__ == "__main__":
    snapshots = load_data()
    for horizon in SUPPORTED_HORIZONS:
        print(train_challenger(snapshots, horizon, MODELS_DIR / "challengers"))
