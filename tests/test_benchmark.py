from unittest.mock import Mock

import pandas as pd
from sklearn.dummy import DummyClassifier

from mortgage_rate_watch.features import build_dataset
from mortgage_rate_watch.features import build_forecast_snapshots as snapshots
from mortgage_rate_watch.modeling.benchmark import FEATURES, evaluate
from mortgage_rate_watch.pipeline.refresh import RETRAIN_STEPS


def test_meetings_only_need_rba_data(monkeypatch, tmp_path):
    dates = tmp_path / "dates.csv"
    outcomes = tmp_path / "rates.csv"
    dates.write_text("decision_date\n2026-12-08\n2026-11-03\n")
    outcomes.write_text(
        "effective_date,change_pct_points,cash_rate_target_pct,decision\n"
        "2026-09-30,0,4.5,HOLD\n"
        "2026-11-04,-0.25,4.25,CUT\n"
        "2026-12-09,0,4.25,HOLD\n"
    )
    monkeypatch.setattr(build_dataset, "RBA_DATES_PATH", dates)
    monkeypatch.setattr(build_dataset, "RBA_OUTCOMES_PATH", outcomes)
    monkeypatch.setattr(build_dataset, "CPI_VALUES_PATH", tmp_path / "absent.csv")
    assert build_dataset.__name__ not in RETRAIN_STEPS
    assert snapshots.load_meetings().decision.tolist() == ["CUT", "HOLD"]


def test_expanding_windows_and_matrix_order():
    dates = pd.to_datetime(["2015", "2016", "2017", "2018", "2019", "2020"])
    data = pd.DataFrame({"decision_date": dates, "decision": ["CUT", "HIKE", "HOLD"] * 2})
    for feature in FEATURES:
        data[feature] = dates.year
    windows = []

    class RecordingDummy(DummyClassifier):
        def fit(self, X, y):
            windows.append(X.iloc[:, 0].tolist())
            return super().fit(X, y)

    scores = evaluate(data, RecordingDummy(strategy="constant", constant=2))
    assert windows == [list(range(2015, year)) for year in range(2018, 2021)]
    assert scores["matrix"] == [[0, 0, 1]] * 3
    assert scores["balanced"] == 1 / 3


def test_refresh_signals_benchmark_only_after_retraining(tmp_path, monkeypatch):
    from mortgage_rate_watch.pipeline import refresh

    output = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(refresh, "refresh_history", lambda: None)
    before = pd.Timestamp("2026-11-04")
    for after, expected in [(before, "false"), (pd.Timestamp("2026-12-09"), "true")]:
        dates = Mock(side_effect=[before, after])
        steps = []
        monkeypatch.setattr(refresh, "latest_rba_effective_date", dates)
        monkeypatch.setattr(refresh, "run_module", steps.append)
        refresh.main()
        assert output.read_text().splitlines()[-1] == f"retrained={expected}"
        assert [step for step in steps if step in RETRAIN_STEPS] == (
            RETRAIN_STEPS if expected == "true" else []
        )
