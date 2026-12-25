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
    monkeypatch.setattr(labour.time, "sleep", Mock())
    response = Mock()
    get = Mock(side_effect=[requests.Timeout(), response])
    monkeypatch.setattr(labour.requests, "get", get)
    assert labour.fetch_page("url") is response
    get.reset_mock()
    get.side_effect = requests.Timeout()
    with pytest.raises(requests.Timeout):
        labour.fetch_page("url")
    assert get.call_count == 3


def http_error(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(str(status), response=response)


def test_abs_503_retries_then_recovers(monkeypatch):
    response = Mock()
    get = Mock(side_effect=[http_error(503), response])
    monkeypatch.setattr(labour.requests, "get", get)
    monkeypatch.setattr(labour.time, "sleep", Mock())
    assert labour.fetch_page("url") is response
    assert get.call_count == 2


@pytest.mark.parametrize(
    "status, age, success",
    [(503, 1, True), (503, 2, False), (403, 1, False), (503, None, False)],
)
def test_index_outage_preserves_only_current_cache(
    tmp_path, monkeypatch, capsys, status, age, success
):
    path = tmp_path / "history.csv"
    monkeypatch.setattr(labour, "OUTPUT_PATH", path)
    monkeypatch.setattr(labour.time, "sleep", Mock())
    get = Mock(side_effect=http_error(status))
    monkeypatch.setattr(labour.requests, "get", get)
    if age:
        today = pd.Timestamp.now(tz="Australia/Sydney").normalize().tz_localize(None)
        period = today.replace(day=1) - pd.offsets.MonthEnd(age)
        path.write_text(
            "reference_period_end,release_date,unemployment_rate_sa,url\n"
            f"{period.date()},{today.date()},4.8,old\n"
        )
        before = path.read_bytes()
    if success:
        labour.refresh()
        assert "::warning::ABS index unavailable" in capsys.readouterr().out
    else:
        with pytest.raises(requests.HTTPError):
            labour.refresh()
    assert get.call_count == (1 if status == 403 else 3)
    assert path.read_bytes() == before if age else not path.exists()


def test_index_outage_rejects_invalid_cache(tmp_path, monkeypatch):
    path = tmp_path / "history.csv"
    path.write_text(
        "reference_period_end,release_date,unemployment_rate_sa,url\n"
        "2026-11-30,2026-12-17,,old\n"
    )
    monkeypatch.setattr(labour, "OUTPUT_PATH", path)
    monkeypatch.setattr(labour, "fetch_release_links", Mock(side_effect=http_error(503)))
    with pytest.raises(ValueError, match="Missing unemployment rates"):
        labour.refresh()


def test_release_page_outage_is_not_an_index_outage(tmp_path, monkeypatch):
    path = tmp_path / "history.csv"
    today = pd.Timestamp.now(tz="Australia/Sydney").normalize().tz_localize(None)
    period = today.replace(day=1) - pd.Timedelta(days=1)
    path.write_text(
        "reference_period_end,release_date,unemployment_rate_sa,url\n"
        f"{period.date()},{today.date()},4.8,old\n"
    )
    monkeypatch.setattr(labour, "OUTPUT_PATH", path)
    links = pd.DataFrame({"reference_period_end": [period], "url": ["updated"]})
    monkeypatch.setattr(labour, "fetch_release_links", lambda: links)
    monkeypatch.setattr(labour, "parse_release_page", Mock(side_effect=http_error(503)))
    with pytest.raises(requests.HTTPError):
        labour.refresh()
