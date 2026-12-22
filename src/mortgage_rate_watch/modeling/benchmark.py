"""Offline comparison on identical expanding annual windows."""

import json

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    log_loss,
)

from mortgage_rate_watch.modeling.train import FEATURES, build_model
from mortgage_rate_watch.modeling.train_horizons import SUPPORTED_HORIZONS, load_data

LABELS = ["CUT", "HIKE", "HOLD"]


def candidates():
    from catboost import CatBoostClassifier
    from xgboost import XGBClassifier

    return {
        "Always HOLD": DummyClassifier(strategy="constant", constant=LABELS.index("HOLD")),
        "Logistic regression": build_model(),
        "Random forest": RandomForestClassifier(class_weight="balanced", random_state=42),
        "XGBoost": XGBClassifier(max_depth=3, random_state=42, n_jobs=1),
        "CatBoost": CatBoostClassifier(
            iterations=100,
            depth=3,
            random_seed=42,
            verbose=False,
            allow_writing_files=False,
            thread_count=1,
        ),
    }


def evaluate(frame, model):
    years = frame.decision_date.dt.year
    truth, probabilities = [], []
    for year in sorted(years[years >= 2018].unique()):
        train = frame[years < year]
        test = frame[years == year]
        model.fit(train[FEATURES], train.decision.map(LABELS.index))
        if list(model.classes_) != list(range(len(LABELS))):
            raise ValueError(f"Incomplete class coverage before {year}")
        truth.extend(test.decision.map(LABELS.index))
        probabilities.extend(model.predict_proba(test[FEATURES]))

    # Remove float32 rounding error before scoring in double precision.
    scores = np.asarray(probabilities, dtype=float)
    scores /= scores.sum(axis=1, keepdims=True)
    prediction = np.argmax(scores, axis=1)
    classes = list(range(len(LABELS)))
    return {
        "accuracy": accuracy_score(truth, prediction),
        "balanced": balanced_accuracy_score(truth, prediction),
        "macroF1": f1_score(truth, prediction, average="macro", labels=classes),
        "loss": log_loss(truth, scores, labels=classes),
        "matrix": confusion_matrix(truth, prediction, labels=classes).tolist(),
    }


def benchmark(data):
    results = []
    for horizon in SUPPORTED_HORIZONS:
        frame = data[data.horizon_days == horizon].sort_values("decision_date")
        dates = frame.loc[frame.decision_date.dt.year >= 2018, "decision_date"]
        if dates.empty or dates.duplicated().any():
            raise ValueError(f"Expected unique evaluation meetings for T-{horizon}")
        results.append(
            {
                "days": horizon,
                "count": len(dates),
                "end": dates.max().date().isoformat(),
                "models": [
                    {"name": name, **evaluate(frame, model)} for name, model in candidates().items()
                ],
            }
        )
    return {"labels": LABELS, "results": results}


if __name__ == "__main__":
    print(json.dumps(benchmark(load_data()), indent=2, allow_nan=False))
