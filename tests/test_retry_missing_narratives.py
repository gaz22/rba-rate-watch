from __future__ import annotations

import pandas as pd

import mortgage_rate_watch.forecasting.retry_missing_narratives as retry_module


def test_retry_missing_narrative_is_generated_once(
    tmp_path,
    monkeypatch,
):
    history_path = (
        tmp_path
        / "live_forecasts.csv"
    )

    history = pd.DataFrame(
        [
            {
                "decision_date":
                    "2026-11-03",

                "horizon_days":
                    7,

                "recorded_at":
                    "2026-10-27T09:30:00+11:00",

                "llm_narrative":
                    pd.NA,

                "llm_model":
                    pd.NA,

                "llm_generated_at":
                    pd.NA,

                "llm_prompt_version":
                    pd.NA,
            }
        ]
    )

    history.to_csv(
        history_path,
        index=False,
    )

    monkeypatch.setattr(
        retry_module,
        "LIVE_FORECASTS_PATH",
        history_path,
    )

    monkeypatch.setattr(
        retry_module,
        "get_stored_forecast_explanation",
        lambda decision_date, horizon: {
            "prediction": "HIKE",
            "runner_up": "HOLD",
        },
    )

    calls = {
        "count": 0,
    }

    def fake_generate_forecast_narrative(
        explanation,
    ):
        calls["count"] += 1

        assert (
            explanation["prediction"]
            == "HIKE"
        )

        return {
            "narrative": (
                "The model forecasts a "
                "HIKE relative to HOLD."
            ),
            "model":
                "openai/gpt-oss-20b",
            "prompt_version":
                "v1",
        }

    monkeypatch.setattr(
        retry_module,
        "generate_forecast_narrative",
        fake_generate_forecast_narrative,
    )

    missing, added = (
        retry_module
        .retry_missing_narratives()
    )

    assert missing == 1
    assert added == 1
    assert calls["count"] == 1

    stored = pd.read_csv(
        history_path
    )

    assert (
        stored.loc[
            0,
            "llm_narrative",
        ]
        == (
            "The model forecasts a "
            "HIKE relative to HOLD."
        )
    )

    assert (
        stored.loc[
            0,
            "llm_model",
        ]
        == "openai/gpt-oss-20b"
    )

    assert (
        stored.loc[
            0,
            "llm_prompt_version",
        ]
        == "v1"
    )

    assert pd.notna(
        stored.loc[
            0,
            "llm_generated_at",
        ]
    )

    # Run again. The immutable stored
    # narrative must not be regenerated.
    missing, added = (
        retry_module
        .retry_missing_narratives()
    )

    assert missing == 0
    assert added == 0

    # Groq-equivalent function was called
    # only once across both runs.
    assert calls["count"] == 1