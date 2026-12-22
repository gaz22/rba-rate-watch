"""Offline comparison on identical expanding annual windows."""

import argparse
import json
from pathlib import Path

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

from mortgage_rate_watch.modeling.attribution import contributions, explain_horizon
from mortgage_rate_watch.modeling.challenger import build_catboost
from mortgage_rate_watch.modeling.train import FEATURES, build_model
from mortgage_rate_watch.modeling.train_horizons import SUPPORTED_HORIZONS, load_data

LABELS = ["CUT", "HIKE", "HOLD"]


def candidates():
    from xgboost import XGBClassifier

    return {
        "Always HOLD": DummyClassifier(strategy="constant", constant=LABELS.index("HOLD")),
        "Logistic regression": build_model(),
        "Random forest": RandomForestClassifier(class_weight="balanced", random_state=42),
        "XGBoost": XGBClassifier(max_depth=3, random_state=42, n_jobs=1),
        "CatBoost": build_catboost(),
    }


START_YEAR = 2018


def evaluate(frame, model, *, effects=None, tree=False):
    years = frame.decision_date.dt.year
    truth, probabilities = [], []
    for year in sorted(years[years >= START_YEAR].unique()):
        train = frame[years < year]
        test = frame[years == year]
        model.fit(train[FEATURES], train.decision.map(LABELS.index))
        if list(model.classes_) != list(range(len(LABELS))):
            raise ValueError(f"Incomplete class coverage before {year}")
        if effects is not None:
            effects.append(contributions(model, test[FEATURES], tree=tree))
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


def benchmark(data, *, explanations=None):
    results = []
    for horizon in SUPPORTED_HORIZONS:
        frame = data[data.horizon_days == horizon].sort_values("decision_date")
        held_out = frame.loc[frame.decision_date.dt.year >= START_YEAR]
        dates = held_out.decision_date
        if dates.empty or dates.duplicated().any():
            raise ValueError(f"Expected unique evaluation meetings for T-{horizon}")
        effects = {"CatBoost": [], "Logistic regression": []} if explanations is not None else {}
        models = []
        for name, model in candidates().items():
            metrics = evaluate(frame, model, effects=effects.get(name), tree=name == "CatBoost")
            models.append({"name": name, **metrics})
        if explanations is not None:
            explanations.append(
                explain_horizon(
                    held_out, LABELS, effects["CatBoost"], effects["Logistic regression"]
                )
            )
        results.append(
            {
                "days": horizon,
                "count": len(dates),
                "end": dates.max().date().isoformat(),
                "models": models,
            }
        )
    return {"labels": LABELS, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--explanations", type=Path, help="Write held-out feature contributions")
    args = parser.parse_args()
    explanations = [] if args.explanations else None
    report = json.dumps(
        benchmark(load_data(), explanations=explanations), indent=2, allow_nan=False
    )
    if args.explanations:
        payload = {"features": FEATURES, "results": explanations}
        args.explanations.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(report)
