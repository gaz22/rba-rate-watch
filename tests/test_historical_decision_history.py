from datetime import date

import pandas as pd

from mortgage_rate_watch.analysis.historical_decision_evidence import (
    HistoricalDecisionEvidence,
)

import mortgage_rate_watch.analysis.historical_decision_history as history_module


def test_historical_rationale_is_stored_once(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "historical_rba_rationales.csv"
    )

    monkeypatch.setattr(
        history_module,
        "HISTORY_PATH",
        history_path,
    )

    evidence = HistoricalDecisionEvidence(
        announcement_date=date(
            2026,
            9,
            29,
        ),
        effective_date=date(
            2026,
            9,
            30,
        ),
        actual_decision="HIKE",
        change_pct_points=0.25,
        previous_cash_rate_pct=4.35,
        new_cash_rate_pct=4.60,
        release_number="2026-27",
        title=(
            "Media Release Statement "
            "by the Monetary Policy Board"
        ),
        source_url=(
            "https://www.rba.gov.au/"
            "media-releases/2026/"
            "mr-26-27.html"
        ),
        statement_text=(
            "Official RBA statement text."
        ),
        source_sha256="test-source-hash",
    )

    monkeypatch.setattr(
        history_module,
        "get_historical_decision_evidence",
        lambda announcement_date: evidence,
    )

    calls = {
        "count": 0,
    }

    def fake_generate(
        supplied_evidence,
    ):
        calls["count"] += 1

        assert (
            supplied_evidence
            is evidence
        )

        return {
            "rba_rationale": (
                "The Board raised the "
                "cash rate."
            ),
            "llm_model":
                "test-model",
            "llm_prompt_version":
                history_module.PROMPT_VERSION,
            "source_sha256":
                evidence.source_sha256,
        }

    monkeypatch.setattr(
        history_module,
        "generate_historical_rba_rationale",
        fake_generate,
    )

    monkeypatch.setenv(
        "GROQ_MODEL",
        "test-model",
    )

    # First call should generate and store.
    created = (
        history_module
        .record_historical_rationale(
            "2026-09-29"
        )
    )

    assert created is True
    assert calls["count"] == 1

    stored = pd.read_csv(
        history_path
    )

    assert len(stored) == 1

    row = stored.iloc[0]

    assert (
        row["announcement_date"]
        == "2026-09-29"
    )

    assert (
        row["effective_date"]
        == "2026-09-30"
    )

    assert (
        row["actual_decision"]
        == "HIKE"
    )

    assert (
        row["source_sha256"]
        == "test-source-hash"
    )

    assert (
        row["rba_rationale"]
        == "The Board raised the cash rate."
    )

    assert (
        row["llm_model"]
        == "test-model"
    )

    assert (
        row["llm_prompt_version"]
        == history_module.PROMPT_VERSION
    )

    # Second identical call must not
    # regenerate or append another row.
    created_again = (
        history_module
        .record_historical_rationale(
            "2026-09-29"
        )
    )

    assert created_again is False
    assert calls["count"] == 1

    stored_again = pd.read_csv(
        history_path
    )

    assert len(stored_again) == 1