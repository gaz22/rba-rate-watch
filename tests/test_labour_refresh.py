from unittest.mock import Mock

import pandas as pd
import pytest
import requests

from mortgage_rate_watch.ingestion import abs_labour_force as labour


def test_refresh_reuses_history_and_fetches_new_release(tmp_path, monkeypatch):
    path = tmp_path / "history.csv"
    monkeypatch.setattr(labour, "OUTPUT_PATH", path)
    links = pd.DataFrame(
        {
            "reference_period_end": pd.to_datetime(["2026-09-30", "2026-10-31"]),
            "url": ["old", "new"],
        }
    )
    links.head(1).assign(release_date="2026-10-15", unemployment_rate_sa=4.7).to_csv(
        path, index=False
    )
    monkeypatch.setattr(labour, "fetch_release_links", lambda: links)
    parse = Mock(
        return_value={"release_date": pd.Timestamp("2026-11-19"), "unemployment_rate_sa": 4.6}
    )
    monkeypatch.setattr(labour, "parse_release_page", parse)
    results = labour.build_labour_force_data()
    labour.validate(results)
    parse.assert_called_once_with("new")
    assert results.unemployment_rate_sa.tolist() == [4.7, 4.6]


def test_abs_timeout_retry_is_bounded(monkeypatch):
    response = Mock()
    get = Mock(side_effect=[requests.Timeout(), response])
    monkeypatch.setattr(labour.requests, "get", get)
    assert labour.fetch_page("url") is response
    get.reset_mock()
    get.side_effect = requests.Timeout()
    with pytest.raises(requests.Timeout):
        labour.fetch_page("url")
    assert get.call_count == 3
