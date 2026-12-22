import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from mortgage_rate_watch.modeling.attribution import contributions
from mortgage_rate_watch.modeling.benchmark import FEATURES, LABELS
from mortgage_rate_watch.modeling.challenger import build_catboost
from mortgage_rate_watch.modeling.train import build_model

REPORTS = Path(__file__).resolve().parents[1] / "frontend/src/app/benchmarks"


@pytest.mark.parametrize("tree", [False, True])
def test_explanations_reconstruct_probabilities_on_unseen_rows(tree):
    if tree:
        pytest.importorskip("catboost")
    model = build_catboost() if tree else build_model()
    x = pd.DataFrame(np.random.default_rng(9).normal(size=(36, len(FEATURES))), columns=FEATURES)
    model.fit(x.iloc[:30], np.tile([0, 1, 2], 10))
    test = x.iloc[30:]
    effects = contributions(model, test, tree=tree)
    assert effects.shape == (6, 3, len(FEATURES) + 1)
    scores = effects.sum(axis=2)
    exp = np.exp(scores - scores.max(axis=1, keepdims=True))
    np.testing.assert_allclose(exp / exp.sum(axis=1, keepdims=True), model.predict_proba(test))


def test_published_explanations_match_benchmark():
    report = json.loads((REPORTS / "report.json").read_text())
    data = json.loads((REPORTS / "explanations.json").read_text())
    assert data["features"] == FEATURES
    assert report["labels"] == LABELS
    for result, explained in zip(report["results"], data["results"], strict=True):
        assert result["days"] == explained["days"]
        meetings = explained["meetings"]
        assert meetings[0]["date"] == result["end"]
        assert len(meetings) == len({m["date"] for m in meetings}) == result["count"]
        assert len(explained["importance"]) == len(FEATURES)
        for key, name in [("cat", "CatBoost"), ("linear", "Logistic regression")]:
            matrix = np.zeros((3, 3), dtype=int)
            for m in meetings:
                assert (pd.Timestamp(m["date"]) - pd.Timestamp(m["forecast"])).days == result[
                    "days"
                ]
                model = m[key]
                assert len(model["effects"]) == len(m["inputs"]) == len(FEATURES)
                assert model["baseline"] + sum(model["effects"]) == pytest.approx(
                    model["margin"], abs=1e-7
                )
                assert model["prediction"] in (m["cat"]["prediction"], m["alternative"])
                assert m["cat"]["prediction"] != m["alternative"]
                if model["margin"] != 0:
                    assert (model["margin"] > 0) == (model["prediction"] == m["cat"]["prediction"])
                matrix[LABELS.index(m["actual"]), LABELS.index(model["prediction"])] += 1
            expected = next(model for model in result["models"] if model["name"] == name)
            assert matrix.tolist() == expected["matrix"]
