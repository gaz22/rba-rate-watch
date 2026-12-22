from __future__ import annotations

import os

from dotenv import load_dotenv
from groq import Groq

from mortgage_rate_watch.analysis.historical_decision_evidence import (
    HistoricalDecisionEvidence,
    get_historical_decision_evidence,
)

load_dotenv()


DEFAULT_MODEL = "openai/gpt-oss-20b"

PROMPT_VERSION = "historical-rba-rationale-v1"


SYSTEM_PROMPT = """
You are writing a concise historical explanation of an
Australian Reserve Bank monetary-policy decision.

You will receive structured metadata and the text of the
official RBA monetary-policy decision statement.

Rules:

1. Use ONLY the supplied official RBA statement as evidence
   for why the RBA made the decision.

2. Do NOT use outside economic knowledge, later information,
   news, market commentary, or your own assumptions.

3. Do NOT introduce economic reasons that are absent from the
   supplied statement.

4. Preserve the RBA's degree of certainty and its
   distinctions between observations, forecasts,
   risks, judgements and policy decisions.

5. Do not imply that every fact mentioned in the statement
   independently caused the decision.

6. You may summarise relationships explicitly described by
   the RBA, but do not invent causal relationships.

7. Do not discuss whether the decision was correct.

8. Do not discuss the forecasting model. Model analysis will
   be handled separately.

9. Do not provide financial advice.

10. Write 3 to 5 concise sentences in plain English.

11. Begin by stating the decision.

12. Attribute the reasoning to the RBA using language such as
    "The Board said", "The RBA noted", or "The Board judged".

13. If the statement expresses uncertainty or risks, preserve
    that uncertainty instead of presenting it as certainty.
    
14. Do not combine separate observations from the statement
    into a new economic characterisation or causal claim unless
    the RBA itself explicitly makes that connection. Prefer the
    RBA's own framing and terminology.
    
15. Preserve qualifiers exactly in meaning.
    Do not strengthen wording such as:
    - "more balanced" into "balanced"
    - "may" into "will"
    - "likely" into certainty
    - "slightly" into materially
    - "broadly" into exactly.

16. Do not introduce causal connectors such as
    "therefore", "because", "so", or "as a result"
    unless that causal relationship is explicitly
    stated or clearly expressed in the official text.

17. When several observations appear near the policy
    decision, report them as observations considered by
    the Board rather than claiming each observation
    caused the decision.

18. Preserve conditions attached to forward guidance.
    Do not shorten a conditional statement in a way
    that changes when or why the RBA said it may act.
""".strip()


def build_rationale_evidence(
    evidence: HistoricalDecisionEvidence,
) -> dict[str, object]:
    """
    Build the only evidence that the LLM is permitted
    to use for the RBA-rationale summary.

    Deliberately excludes:
    - model forecasts
    - market data
    - labour data
    - later economic data
    """

    return {
        "announcement_date":
            evidence.announcement_date.isoformat(),

        "effective_date":
            evidence.effective_date.isoformat(),

        "actual_decision":
            evidence.actual_decision,

        "change_pct_points":
            evidence.change_pct_points,

        "previous_cash_rate_pct":
            evidence.previous_cash_rate_pct,

        "new_cash_rate_pct":
            evidence.new_cash_rate_pct,

        "release_number":
            evidence.release_number,

        "official_statement":
            evidence.statement_text,
    }


def build_user_prompt(
    evidence: HistoricalDecisionEvidence,
) -> str:
    structured = build_rationale_evidence(
        evidence
    )

    return f"""
Historical RBA decision evidence:

Announcement date:
{structured["announcement_date"]}

Effective date:
{structured["effective_date"]}

Actual decision:
{structured["actual_decision"]}

Cash-rate change:
{structured["change_pct_points"]:+.2f} percentage points

Previous cash rate:
{structured["previous_cash_rate_pct"]:.2f}%

New cash rate:
{structured["new_cash_rate_pct"]:.2f}%

Official RBA media release:
{structured["release_number"]}

Official statement:

--- BEGIN OFFICIAL RBA STATEMENT ---

{structured["official_statement"]}

--- END OFFICIAL RBA STATEMENT ---

Explain the RBA's stated rationale for this decision.

Remember:
- explain only what the official statement supports;
- do not add outside economic explanations;
- do not discuss our forecasting model.
""".strip()


def generate_historical_rba_rationale(
    evidence: HistoricalDecisionEvidence,
) -> dict[str, str]:
    api_key = os.environ.get(
        "GROQ_API_KEY"
    )

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is not configured."
        )

    model = os.environ.get(
        "GROQ_MODEL",
        DEFAULT_MODEL,
    )

    client = Groq(
        api_key=api_key
    )

    response = (
        client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content":
                        SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content":
                        build_user_prompt(
                            evidence
                        ),
                },
            ],
            temperature=0.0,
            max_completion_tokens=4096,
            **({"reasoning_effort": "low"} if model.startswith("openai/gpt-oss-") else {}),
        )
    )

    content = (
        response.choices[0]
        .message.content
    )

    if content is None:
        raise ValueError(
            "Groq returned an empty "
            "historical rationale."
        )

    rationale = "\n".join(line.rstrip() for line in content.strip().splitlines())

    if not rationale:
        raise ValueError(
            "Groq returned a blank "
            "historical rationale."
        )

    return {
        "rba_rationale":
            rationale,

        "llm_model":
            model,

        "llm_prompt_version":
            PROMPT_VERSION,

        "source_sha256":
            evidence.source_sha256,
    }


def main() -> None:
    evidence = (
        get_historical_decision_evidence(
            "2026-09-29"
        )
    )

    result = (
        generate_historical_rba_rationale(
            evidence
        )
    )

    print(
        "Decision:",
        evidence.actual_decision,
    )

    print(
        "Source:",
        evidence.source_url,
    )

    print(
        "Model:",
        result[
            "llm_model"
        ],
    )

    print(
        "Prompt:",
        result[
            "llm_prompt_version"
        ],
    )

    print()
    print(
        "RBA stated rationale"
    )

    print(
        "--------------------"
    )

    print(
        result[
            "rba_rationale"
        ]
    )


if __name__ == "__main__":
    main()