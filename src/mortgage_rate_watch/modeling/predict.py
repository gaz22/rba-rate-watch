from argparse import ArgumentParser

import joblib
import pandas as pd

from mortgage_rate_watch.config import (
    PROCESSED_DATA_DIR,
    MODELS_DIR,
)

from mortgage_rate_watch.modeling.train import FEATURES

# MODEL_DIR = PROJECT_ROOT / "models"

RBA_PATH = (
    PROCESSED_DATA_DIR / "rba_decisions.csv"
)

MARKET_PATH = (
    PROCESSED_DATA_DIR
    / "rba_market_rates_daily.csv"
)

LABOUR_PATH = (
    PROCESSED_DATA_DIR
    / "abs_labour_force_releases.csv"
)

SUPPORTED_HORIZONS = {
    1,
    7,
}


def get_model_path(
    horizon: int,
):
    if horizon not in SUPPORTED_HORIZONS:
        raise ValueError(
            f"Unsupported horizon: {horizon}. "
            f"Supported horizons: "
            f"{sorted(SUPPORTED_HORIZONS)}"
        )

    return (
        MODELS_DIR
        / f"rate_direction_v05_h{horizon}.joblib"
    )

def load_current_cash_rate(
    as_of: pd.Timestamp,
) -> float:
    rba = pd.read_csv(
        RBA_PATH,
        parse_dates=["effective_date"],
    )

    available = (
        rba[
            rba["effective_date"] <= as_of
        ]
        .sort_values("effective_date")
    )

    if available.empty:
        raise ValueError(
            f"No cash-rate data available "
            f"by {as_of.date()}."
        )

    return float(
        available.iloc[-1][
            "cash_rate_target_pct"
        ]
    )


def load_latest_market(
    as_of: pd.Timestamp,
) -> pd.Series:
    market = pd.read_csv(
        MARKET_PATH,
        parse_dates=["market_date"],
    )

    available = (
        market[
            market["market_date"] <= as_of
        ]
        .sort_values("market_date")
    )

    if available.empty:
        raise ValueError(
            f"No market data available "
            f"by {as_of.date()}."
        )

    return available.iloc[-1]


def load_latest_labour(
    as_of: pd.Timestamp,
) -> pd.Series:
    labour = pd.read_csv(
        LABOUR_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    )

    labour = (
        labour
        .sort_values("release_date")
        .reset_index(drop=True)
    )

    labour["unemployment_change_1m"] = (
        labour["unemployment_rate_sa"].diff(1)
    )

    labour["unemployment_change_3m"] = (
        labour["unemployment_rate_sa"].diff(3)
    )

    available = labour[
        labour["release_date"] <= as_of
    ]

    if available.empty:
        raise ValueError(
            f"No labour data available "
            f"by {as_of.date()}."
        )

    return available.iloc[-1]


def build_snapshot(
    forecast_date: pd.Timestamp,
) -> tuple[pd.DataFrame, dict]:
    cash_rate = load_current_cash_rate(
        forecast_date
    )

    market = load_latest_market(
        forecast_date
    )

    labour = load_latest_labour(
        forecast_date
    )

    bank_bill_spread = (
        market["bank_bill_90d_pct"]
        - cash_rate
    )

    snapshot = pd.DataFrame(
        [
            {
                "bank_bill_spread":
                    bank_bill_spread,
                "bank_bill_change_5d":
                    market[
                        "bank_bill_change_5d"
                    ],
                "bank_bill_change_20d":
                    market[
                        "bank_bill_change_20d"
                    ],
                "unemployment_rate_sa":
                    labour[
                        "unemployment_rate_sa"
                    ],
                "unemployment_change_1m":
                    labour[
                        "unemployment_change_1m"
                    ],
                "unemployment_change_3m":
                    labour[
                        "unemployment_change_3m"
                    ],
            }
        ]
    )

    if snapshot[FEATURES].isna().any().any():
        raise ValueError(
            "Missing values in prediction snapshot."
        )

    metadata = {
        "cash_rate": cash_rate,
        "market_date":
            market["market_date"],
        "bank_bill_90d_pct":
            market["bank_bill_90d_pct"],
        "labour_release_date":
            labour["release_date"],
        "labour_reference_period":
            labour["reference_period_end"],
    }

    return snapshot[FEATURES], metadata


def predict_meeting(
    decision_date: pd.Timestamp,
    horizon: int,
) -> pd.DataFrame:
    forecast_date = (
        decision_date
        - pd.Timedelta(days=horizon)
    )

    today = pd.Timestamp.now(
        tz="Australia/Sydney"
    ).date()

    if forecast_date.date() > today:
        raise ValueError(
            f"T-{horizon} forecast for "
            f"{decision_date.date()} is not "
            f"available yet. "
            f"Forecast date is "
            f"{forecast_date.date()}."
        )

    model_path = get_model_path(
        horizon
    )

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model not found: {model_path}"
        )

    model = joblib.load(
        model_path
    )

    snapshot, metadata = build_snapshot(
        forecast_date
    )

    probabilities = model.predict_proba(
        snapshot
    )[0]

    classes = model.named_steps[
        "classifier"
    ].classes_

    probability_map = dict(
        zip(
            classes,
            probabilities,
        )
    )

    prediction = max(
        probability_map,
        key=probability_map.get,
    )

    return pd.DataFrame(
        [
            {
                "decision_date":
                    decision_date.date(),
                "forecast_date":
                    forecast_date.date(),
                "horizon_days":
                    horizon,
                "prediction":
                    prediction,
                "p_cut":
                    probability_map["CUT"],
                "p_hold":
                    probability_map["HOLD"],
                "p_hike":
                    probability_map["HIKE"],
                **metadata,
            }
        ]
    )
    
def main() -> None:
    parser = ArgumentParser()

    parser.add_argument(
        "--decision-date",
        required=True,
        help=(
            "RBA decision date in "
            "YYYY-MM-DD format."
        ),
    )

    parser.add_argument(
        "--horizon",
        required=True,
        type=int,
        choices=sorted(
            SUPPORTED_HORIZONS
        ),
        help="Forecast horizon in days.",
    )

    args = parser.parse_args()

    decision_date = pd.Timestamp(
        args.decision_date
    )

    forecast = predict_meeting(
        decision_date,
        args.horizon,
    )

    print()
    print("RBA meeting forecast:")
    print(
        forecast.to_string(
            index=False
        )
    )

    print()

    row = forecast.iloc[0]

    print(
        f"Most likely outcome: "
        f"{row['prediction']}"
    )

    print(
        f"CUT:  {row['p_cut']:.1%}"
    )

    print(
        f"HOLD: {row['p_hold']:.1%}"
    )

    print(
        f"HIKE: {row['p_hike']:.1%}"
    )


if __name__ == "__main__":
    main()