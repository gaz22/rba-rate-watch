from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from mortgage_rate_watch.config import LIVE_FORECASTS_PATH, PROCESSED_DATA_DIR
from mortgage_rate_watch.forecasting.performance import VALID_OUTCOMES

RBA_PATH = PROCESSED_DATA_DIR / "rba_decisions.csv"


def resolve_outcomes() -> int:
    """Resolve pending forecasts against published effective rates only."""
    if not LIVE_FORECASTS_PATH.exists() or not LIVE_FORECASTS_PATH.stat().st_size:
        return 0

    # Preserve original timestamps, floating-point strings and multiline narratives.
    history = pd.read_csv(LIVE_FORECASTS_PATH, dtype=str, keep_default_na=False)
    pending = history["actual"].str.upper().eq("PENDING")
    if not pending.any():
        return 0

    rates = pd.read_csv(RBA_PATH, parse_dates=["effective_date"])
    updated = 0
    for index, value in history.loc[pending, "decision_date"].items():
        meeting = pd.Timestamp(value).normalize()
        # Same four-day effective-date window as historical decision evidence.
        matches = rates.loc[
            rates.effective_date.between(meeting, meeting + pd.Timedelta(days=4)),
            "decision",
        ]
        if len(matches) == 1 and matches.iloc[0] in VALID_OUTCOMES:
            history.at[index, "actual"] = matches.iloc[0]
            updated += 1

    if updated:
        with NamedTemporaryFile(dir=LIVE_FORECASTS_PATH.parent, delete=False) as tmp:
            path = Path(tmp.name)
        try:
            history.to_csv(path, index=False)
            path.chmod(LIVE_FORECASTS_PATH.stat().st_mode & 0o777)
            path.replace(LIVE_FORECASTS_PATH)
        finally:
            path.unlink(missing_ok=True)
    return updated


if __name__ == "__main__":
    print(f"Resolved {resolve_outcomes()} live forecasts.")
