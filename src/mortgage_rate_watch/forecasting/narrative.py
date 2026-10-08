import json
import os
from typing import Any

from dotenv import load_dotenv
from groq import Groq


load_dotenv()


DEFAULT_MODEL = "openai/gpt-oss-20b"


SYSTEM_PROMPT = """
You explain forecasts from an RBA cash-rate
direction model.

You MUST use only the structured evidence
provided to you.

Rules:

1. Do not introduce outside economic facts,
   news, inflation data, RBA commentary,
   forecasts, or market information.

2. Do not invent reasons that are not present
   in the supplied model evidence.

3. Feature contributions are pairwise model
   contributions. They show whether a feature
   supports the predicted class relative to
   the runner-up class.

4. Always describe supporting signals using
   wording such as:
   "supports HIKE relative to HOLD".

5. Always describe opposing signals using
   wording such as:
   "pushes against HIKE relative to HOLD".

6. Never say that a feature:
   - points to an actual RBA decision,
   - causes an RBA decision,
   - implies the RBA will act,
   - favours an outcome outside the context
     of this model.

7. When mentioning probabilities, call them
   "model probabilities".

8. Model probabilities are not calibrated
   market probabilities.

9. Do not give financial advice.

10. Write 2 to 3 concise sentences.

11. Mention:
    - the predicted outcome,
    - the runner-up,
    - the strongest supporting signals,
    - and, if present, the strongest signal
      pushing against the prediction.

12. Do not report logit margins unless they
    are necessary for clarity. Prefer plain
    English over model internals.
    
13. Express model probabilities as percentages
    in prose. For example, 0.72 should be
    written as 72%.

Use plain English suitable for a public
dashboard.
""".strip()

def build_narrative_evidence(
    explanation: dict[str, Any],
) -> dict[str, Any]:
    """
    Build the only evidence the LLM is
    allowed to use.

    The LLM never receives raw external news
    or unrestricted economic context.
    """

    return {
        "prediction": (
            explanation["prediction"]
        ),
        "runner_up": (
            explanation["runner_up"]
        ),
        "prediction_probability": (
            explanation[
                "prediction_probability"
            ]
        ),
        "runner_up_probability": (
            explanation[
                "runner_up_probability"
            ]
        ),
        "logit_margin": (
            explanation[
                "logit_margin"
            ]
        ),
        "signals": [
            {
                "label": signal["label"],
                "value": signal["value"],
                "unit": signal["unit"],
                "margin": signal["margin"],
                "direction": (
                    signal["direction"]
                ),
            }
            for signal
            in explanation["signals"]
        ],
    }


def generate_forecast_narrative(
    explanation: dict[str, Any],
) -> dict[str, str]:
    """
    Convert a deterministic stored forecast
    explanation into a short plain-English
    narrative using Groq.

    This function does not rerun the forecast
    model and does not fetch external data.
    """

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

    evidence = (
        build_narrative_evidence(
            explanation
        )
    )

    client = Groq(
        api_key=api_key
    )

    completion = (
        client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        SYSTEM_PROMPT
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Explain this stored "
                        "forecast using only "
                        "the supplied evidence."
                        "\n\n"
                        + json.dumps(
                            evidence,
                            indent=2,
                        )
                    ),
                },
            ],
        )
    )

    content = (
        completion
        .choices[0]
        .message
        .content
    )

    if not content:
        raise ValueError(
            "Groq returned an empty narrative."
        )

    narrative = content.strip()

    return {
        "narrative": narrative,
        "model": model,
    }