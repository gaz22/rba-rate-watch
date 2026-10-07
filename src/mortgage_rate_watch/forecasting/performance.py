import pandas as pd

from mortgage_rate_watch.config import (
    LIVE_FORECASTS_PATH,
)


VALID_OUTCOMES = {
    "CUT",
    "HOLD",
    "HIKE",
}


def calculate_live_performance() -> dict:
    if not LIVE_FORECASTS_PATH.exists():
        return _empty_performance()

    if LIVE_FORECASTS_PATH.stat().st_size == 0:
        return _empty_performance()

    history = pd.read_csv(
        LIVE_FORECASTS_PATH
    )

    if history.empty:
        return _empty_performance()

    history["prediction"] = (
        history["prediction"]
        .astype(str)
        .str.upper()
    )

    history["actual"] = (
        history["actual"]
        .astype(str)
        .str.upper()
    )

    resolved = history[
        history["actual"].isin(
            VALID_OUTCOMES
        )
    ].copy()

    pending = history[
        history["actual"] == "PENDING"
    ]

    if resolved.empty:
        overall_accuracy = None
    else:
        overall_accuracy = float(
            (
                resolved["prediction"]
                == resolved["actual"]
            ).mean()
        )

    by_horizon = []

    for horizon in [1, 7]:
        horizon_rows = resolved[
            resolved["horizon_days"]
            == horizon
        ]

        if horizon_rows.empty:
            accuracy = None
        else:
            accuracy = float(
                (
                    horizon_rows[
                        "prediction"
                    ]
                    == horizon_rows[
                        "actual"
                    ]
                ).mean()
            )

        by_horizon.append(
            {
                "horizon_days": horizon,
                "resolved_forecasts": int(
                    len(horizon_rows)
                ),
                "accuracy": accuracy,
            }
        )

    return {
        "total_forecasts": int(
            len(history)
        ),
        "resolved_forecasts": int(
            len(resolved)
        ),
        "pending_forecasts": int(
            len(pending)
        ),
        "overall_accuracy": (
            overall_accuracy
        ),
        "by_horizon": by_horizon,
    }


def _empty_performance() -> dict:
    return {
        "total_forecasts": 0,
        "resolved_forecasts": 0,
        "pending_forecasts": 0,
        "overall_accuracy": None,
        "by_horizon": [
            {
                "horizon_days": 1,
                "resolved_forecasts": 0,
                "accuracy": None,
            },
            {
                "horizon_days": 7,
                "resolved_forecasts": 0,
                "accuracy": None,
            },
        ],
    }