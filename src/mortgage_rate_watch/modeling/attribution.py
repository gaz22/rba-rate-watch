"""Explain held-out predictions while their annual models are still fitted."""

import numpy as np

from mortgage_rate_watch.modeling.train import FEATURES


def contributions(model, features, *, tree):
    """Return [meeting, class, feature plus baseline] in raw score units."""
    if tree:
        from catboost import Pool

        values = model.get_feature_importance(Pool(features), type="ShapValues", thread_count=1)
        raw = model.predict(features, prediction_type="RawFormulaVal")
    else:
        classifier = model.named_steps["classifier"]
        scaled = model.named_steps["scaler"].transform(features)
        terms = scaled[:, None, :] * classifier.coef_[None, :, :]
        intercepts = np.broadcast_to(classifier.intercept_, terms.shape[:2])
        values = np.dstack((terms, intercepts))
        raw = model.decision_function(features)

    np.testing.assert_allclose(values.sum(axis=2), raw, rtol=1e-7, atol=1e-8)
    return values


def explain_horizon(frame, labels, tree_values, linear_values):
    """Compare both models on the same class pair, even when they disagree."""
    tree = np.concatenate(tree_values)
    linear = np.concatenate(linear_values)
    if len(frame) != len(tree) or tree.shape != linear.shape:
        raise ValueError("Backtest explanations are not aligned")

    def breakdown(values, winner, other):
        delta = values[winner] - values[other]
        return {
            "prediction": labels[values.sum(axis=1).argmax()],
            "baseline": round(float(delta[-1]), 8),
            "effects": delta[:-1].round(8).tolist(),
            "margin": round(float(delta.sum()), 8),
        }

    meetings = []
    for (_, row), cat, lr in zip(frame.iterrows(), tree, linear, strict=True):
        winner, runner_up = np.argsort(-cat.sum(axis=1), kind="stable")[:2]
        alternative = lr.sum(axis=1).argmax()
        if alternative == winner:
            alternative = runner_up
        meetings.append(
            {
                "date": row.decision_date.date().isoformat(),
                "forecast": row.forecast_date.date().isoformat(),
                "actual": row.decision,
                "inputs": row[FEATURES].to_numpy(dtype=float).round(8).tolist(),
                "alternative": labels[alternative],
                "cat": breakdown(cat, winner, alternative),
                "linear": breakdown(lr, winner, alternative),
            }
        )

    return {
        "days": int(frame.horizon_days.iloc[0]),
        "importance": np.abs(tree[:, :, :-1]).mean(axis=(0, 1)).round(8).tolist(),
        "meetings": meetings[::-1],
    }
