from unittest.mock import Mock

import pandas as pd

from mortgage_rate_watch.forecasting import resolve_outcomes as resolver
from mortgage_rate_watch.ingestion import rba_decision_statements as statements
from mortgage_rate_watch.pipeline import refresh


def test_only_resolve_unambiguous_pending_outcomes(tmp_path, monkeypatch):
    forecasts = tmp_path / "history.csv"
    rates = tmp_path / "rates.csv"
    monkeypatch.setattr(resolver, "LIVE_FORECASTS_PATH", forecasts)
    monkeypatch.setattr(resolver, "RBA_PATH", rates)
    forecasts.write_text(
        "decision_date,actual,note\n"
        '2026-11-03 00:00:00,PENDING,"first\nsecond"\n'
        "2026-11-03,PENDING,0.1234567890123456789\n"
        "2026-11-03,CUT,already recorded\n"
        "2026-12-08,PENDING,ambiguous\n"
        "2027-02-09,PENDING,future\n"
    )
    rates.write_text("effective_date,decision\n2026-11-04,HIKE\n2026-12-09,HOLD\n2026-12-10,CUT\n")
    assert resolver.resolve_outcomes() == 2
    saved = forecasts.read_bytes()
    data = pd.read_csv(forecasts, dtype=str)
    assert data.actual.tolist() == ["HIKE", "HIKE", "CUT", "PENDING", "PENDING"]
    assert data.note.iloc[:2].tolist() == ["first\nsecond", "0.1234567890123456789"]
    assert resolver.resolve_outcomes() == 0
    assert forecasts.read_bytes() == saved


def test_statement_refresh_keeps_older_years_and_skips_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(refresh, "PROCESSED_DATA_DIR", tmp_path)
    monkeypatch.setattr(statements, "OUTPUT_PATH", tmp_path / "statements.csv")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    (tmp_path / "rba_decision_dates.csv").write_text("decision_date\n2025-11-04\n2026-12-08\n")
    rows = pd.DataFrame(
        {
            "decision_date": pd.to_datetime(["2025-11-04", "2026-12-08"]),
            "source_url": ["old", "new"],
        }
    ).reindex(columns=statements.OUTPUT_COLUMNS, fill_value="example")
    statements.save_rba_decision_statements(rows.head(1))
    fetch = Mock(return_value=rows.tail(1))
    monkeypatch.setattr(statements, "fetch_rba_decision_statements", fetch)
    refresh.refresh_history()
    refresh.refresh_history()
    fetch.assert_called_once_with(start_year=2026)
    assert statements._load_existing_statements().source_url.tolist() == ["old", "new"]
