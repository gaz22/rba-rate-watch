import os
from pathlib import Path


DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROJECT_ROOT = Path(
    os.environ.get(
        "MRW_PROJECT_ROOT",
        str(DEFAULT_PROJECT_ROOT),
    )
).resolve()

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = PROJECT_ROOT / "models"

FORECASTS_DIR = (
    DATA_DIR
    / "forecasts"
)

LIVE_FORECASTS_PATH = (
    FORECASTS_DIR
    / "live_forecasts.csv"
)