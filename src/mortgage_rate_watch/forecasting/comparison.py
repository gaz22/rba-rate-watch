"""Score paired live predictions without modifying either forecast log."""

import csv
from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel

from mortgage_rate_watch.config import LIVE_FORECASTS_PATH
from mortgage_rate_watch.forecasting.performance import VALID_OUTCOMES
from mortgage_rate_watch.forecasting.record_challenger import SHADOW_PATH
from mortgage_rate_watch.modeling.train_horizons import SUPPORTED_HORIZONS


class Pair(BaseModel):
    decision_date: date
    horizon_days: int
    champion: str
    challenger: str
    actual: str | None


class Scores(BaseModel):
    paired: int
    resolved: int
    champion_accuracy: float | None
    challenger_accuracy: float | None


class Comparison(BaseModel):
    overall: Scores
    by_horizon: dict[int, Scores]
    forecasts: list[Pair]


def _history(path: Path) -> dict[tuple[date, int], dict[str, str]]:
    rows = {}
    if not path.exists():
        return rows
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            meeting = datetime.fromisoformat(row["decision_date"]).date()
            horizon = int(row["horizon_days"])
            key = (meeting, horizon)
            if key in rows:
                raise ValueError("Duplicate meeting and horizon")
            scheduled = meeting - timedelta(days=horizon)
            if (
                horizon not in SUPPORTED_HORIZONS
                or datetime.fromisoformat(row["forecast_date"]).date() != scheduled
                or row["prediction"] not in VALID_OUTCOMES
            ):
                raise ValueError("Invalid forecast")
            rows[key] = row
    return rows


def _scores(pairs: list[Pair]) -> Scores:
    resolved = [p for p in pairs if p.actual is not None]
    n = len(resolved)
    return Scores(
        paired=len(pairs),
        resolved=n,
        champion_accuracy=sum(p.champion == p.actual for p in resolved) / n if n else None,
        challenger_accuracy=sum(p.challenger == p.actual for p in resolved) / n if n else None,
    )


def compare_forecasts() -> Comparison:
    live = _history(LIVE_FORECASTS_PATH)
    shadow = _history(SHADOW_PATH)
    pairs = []
    for key in sorted(live.keys() & shadow.keys(), reverse=True):
        champion, challenger = live[key], shadow[key]
        if champion["recorded_at"] != challenger["champion_recorded_at"]:
            raise ValueError("Challenger references a different production forecast")
        actual = champion["actual"]
        if actual != "PENDING" and actual not in VALID_OUTCOMES:
            raise ValueError("Invalid outcome")
        pairs.append(
            Pair(
                decision_date=key[0],
                horizon_days=key[1],
                champion=champion["prediction"],
                challenger=challenger["prediction"],
                actual=None if actual == "PENDING" else actual,
            )
        )
    return Comparison(
        overall=_scores(pairs),
        by_horizon={
            days: _scores([p for p in pairs if p.horizon_days == days])
            for days in SUPPORTED_HORIZONS
        },
        forecasts=pairs,
    )
