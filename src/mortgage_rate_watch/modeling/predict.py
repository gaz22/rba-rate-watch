import joblib
import pandas as pd

from mortgage_rate_watch.config import (
    MODELS_DIR,
    PROCESSED_DATA_DIR,
)


SUPPORTED_HORIZONS = {
    1,
    7,
}


FEATURES = [
    "bank_bill_spread",
    "bank_bill_change_5d",
    "bank_bill_change_20d",
    "unemployment_rate_sa",
    "unemployment_change_1m",
    "unemployment_change_3m",
]


RBA_PATH = (
    PROCESSED_DATA_DIR
    / "rba_decisions.csv"
)

MARKET_PATH = (
    PROCESSED_DATA_DIR
    / "rba_market_rates_daily.csv"
)

LABOUR_PATH = (
    PROCESSED_DATA_DIR
    / "abs_labour_force_releases.csv"
)


def get_model_path(
    horizon: int,
):
    if horizon not in SUPPORTED_HORIZONS:
        raise ValueError(
            f"Unsupported horizon {horizon}. "
            f"Supported horizons: "
            f"{sorted(SUPPORTED_HORIZONS)}"
        )

    return (
        MODELS_DIR
        / f"rate_direction_v05_h"
        f"{horizon}.joblib"
    )


def load_rba_data() -> pd.DataFrame:
    data = pd.read_csv(
        RBA_PATH,
        parse_dates=[
            "effective_date",
        ],
    )

    return data.sort_values(
        "effective_date"
    ).reset_index(
        drop=True
    )


def load_market_data() -> pd.DataFrame:
    data = pd.read_csv(
        MARKET_PATH,
        parse_dates=[
            "market_date",
        ],
    )

    return data.sort_values(
        "market_date"
    ).reset_index(
        drop=True
    )


def load_labour_data() -> pd.DataFrame:
    data = pd.read_csv(
        LABOUR_PATH,
        parse_dates=[
            "reference_period_end",
            "release_date",
        ],
    )

    return data.sort_values(
        "release_date"
    ).reset_index(
        drop=True
    )


def build_point_in_time_snapshot(
    forecast_date: pd.Timestamp,
) -> pd.DataFrame:
    """
    Construct the feature row using only
    information available on or before
    forecast_date.
    """

    rba = load_rba_data()
    market = load_market_data()
    labour = load_labour_data()

    # ---------------------------------------------------------
    # Cash rate known at forecast date
    # ---------------------------------------------------------

    rba_available = rba[
        rba["effective_date"]
        <= forecast_date
    ]

    if rba_available.empty:
        raise ValueError(
            "No RBA cash-rate data "
            f"available by {forecast_date.date()}."
        )

    latest_rba = (
        rba_available.iloc[-1]
    )

    cash_rate_before_pct = float(
        latest_rba[
            "cash_rate_target_pct"
        ]
    )

    # ---------------------------------------------------------
    # Market data known at forecast date
    # ---------------------------------------------------------

    market_available = market[
        market["market_date"]
        <= forecast_date
    ].copy()

    if market_available.empty:
        raise ValueError(
            "No market data available "
            f"by {forecast_date.date()}."
        )

    market_available = (
        market_available
        .sort_values(
            "market_date"
        )
        .reset_index(
            drop=True
        )
    )

    # Calculate changes from the exact
    # point-in-time market series.
    market_available[
        "bank_bill_change_5d"
    ] = (
        market_available[
            "bank_bill_90d_pct"
        ].diff(5)
    )

    market_available[
        "bank_bill_change_20d"
    ] = (
        market_available[
            "bank_bill_90d_pct"
        ].diff(20)
    )

    latest_market = (
        market_available.iloc[-1]
    )

    if pd.isna(
        latest_market[
            "bank_bill_change_5d"
        ]
    ):
        raise ValueError(
            "Insufficient market history "
            "to calculate 5-day change."
        )

    if pd.isna(
        latest_market[
            "bank_bill_change_20d"
        ]
    ):
        raise ValueError(
            "Insufficient market history "
            "to calculate 20-day change."
        )

    bank_bill_90d_pct = float(
        latest_market[
            "bank_bill_90d_pct"
        ]
    )

    bank_bill_spread = (
        bank_bill_90d_pct
        - cash_rate_before_pct
    )

    bank_bill_change_5d = float(
        latest_market[
            "bank_bill_change_5d"
        ]
    )

    bank_bill_change_20d = float(
        latest_market[
            "bank_bill_change_20d"
        ]
    )

    # ---------------------------------------------------------
    # Labour data known at forecast date
    # ---------------------------------------------------------

    labour_available = labour[
        labour["release_date"]
        <= forecast_date
    ].copy()

    if labour_available.empty:
        raise ValueError(
            "No labour-force data "
            f"available by {forecast_date.date()}."
        )

    labour_available = (
        labour_available
        .sort_values(
            "release_date"
        )
        .reset_index(
            drop=True
        )
    )

    labour_available[
        "unemployment_change_1m"
    ] = (
        labour_available[
            "unemployment_rate_sa"
        ].diff(1)
    )

    labour_available[
        "unemployment_change_3m"
    ] = (
        labour_available[
            "unemployment_rate_sa"
        ].diff(3)
    )

    latest_labour = (
        labour_available.iloc[-1]
    )

    if pd.isna(
        latest_labour[
            "unemployment_change_1m"
        ]
    ):
        raise ValueError(
            "Insufficient labour history "
            "to calculate 1-month change."
        )

    if pd.isna(
        latest_labour[
            "unemployment_change_3m"
        ]
    ):
        raise ValueError(
            "Insufficient labour history "
            "to calculate 3-month change."
        )

    # ---------------------------------------------------------
    # Final point-in-time snapshot
    # ---------------------------------------------------------

    snapshot = pd.DataFrame(
        [
            {
                "cash_rate_before_pct":
                    cash_rate_before_pct,

                "market_date":
                    latest_market[
                        "market_date"
                    ],

                "bank_bill_90d_pct":
                    bank_bill_90d_pct,

                "bank_bill_spread":
                    bank_bill_spread,

                "bank_bill_change_5d":
                    bank_bill_change_5d,

                "bank_bill_change_20d":
                    bank_bill_change_20d,

                "labour_release_date":
                    latest_labour[
                        "release_date"
                    ],

                "labour_reference_period":
                    latest_labour[
                        "reference_period_end"
                    ],

                "unemployment_rate_sa":
                    float(
                        latest_labour[
                            "unemployment_rate_sa"
                        ]
                    ),

                "unemployment_change_1m":
                    float(
                        latest_labour[
                            "unemployment_change_1m"
                        ]
                    ),

                "unemployment_change_3m":
                    float(
                        latest_labour[
                            "unemployment_change_3m"
                        ]
                    ),
            }
        ]
    )

    return snapshot


def predict_meeting(
    decision_date: pd.Timestamp,
    horizon: int,
    include_features: bool = False,
) -> pd.DataFrame:
    if horizon not in SUPPORTED_HORIZONS:
        raise ValueError(
            f"Unsupported horizon {horizon}. "
            f"Supported horizons: "
            f"{sorted(SUPPORTED_HORIZONS)}"
        )

    decision_date = pd.Timestamp(
        decision_date
    ).normalize()

    forecast_date = (
        decision_date
        - pd.Timedelta(
            days=horizon
        )
    )

    today = (
        pd.Timestamp.now(
            tz="Australia/Sydney"
        ).date()
    )

    if (
        forecast_date.date()
        > today
    ):
        raise ValueError(
            "Forecast date "
            f"{forecast_date.date()} "
            "is in the future."
        )

    # ---------------------------------------------------------
    # Build exact point-in-time input
    # ---------------------------------------------------------

    snapshot = (
        build_point_in_time_snapshot(
            forecast_date
        )
    )

    X = snapshot[
        FEATURES
    ].copy()

    # ---------------------------------------------------------
    # Load horizon-specific model
    # ---------------------------------------------------------

    model_path = get_model_path(
        horizon
    )

    if not model_path.exists():
        raise FileNotFoundError(
            f"Model artifact not found: "
            f"{model_path}"
        )

    model = joblib.load(
        model_path
    )

    # ---------------------------------------------------------
    # Predict
    # ---------------------------------------------------------

    probabilities = (
        model.predict_proba(X)[0]
    )

    classes = [
        str(class_name)
        for class_name
        in model.classes_
    ]

    probability_by_class = {
        class_name: float(
            probability
        )
        for class_name, probability
        in zip(
            classes,
            probabilities,
        )
    }

    prediction = str(
        model.predict(X)[0]
    )

    required_classes = {
        "CUT",
        "HOLD",
        "HIKE",
    }

    missing_classes = (
        required_classes
        - set(
            probability_by_class
        )
    )

    if missing_classes:
        raise ValueError(
            "Model is missing expected "
            "classes: "
            f"{sorted(missing_classes)}"
        )

    # ---------------------------------------------------------
    # Public prediction result
    # ---------------------------------------------------------

    result = pd.DataFrame(
        [
            {
                "decision_date":
                    decision_date,

                "forecast_date":
                    forecast_date,

                "horizon_days":
                    horizon,

                "prediction":
                    prediction,

                "p_cut":
                    probability_by_class[
                        "CUT"
                    ],

                "p_hold":
                    probability_by_class[
                        "HOLD"
                    ],

                "p_hike":
                    probability_by_class[
                        "HIKE"
                    ],

                "cash_rate":
                    float(
                        snapshot.iloc[0][
                            "cash_rate_before_pct"
                        ]
                    ),

                "market_date":
                    snapshot.iloc[0][
                        "market_date"
                    ],

                "bank_bill_90d_pct":
                    float(
                        snapshot.iloc[0][
                            "bank_bill_90d_pct"
                        ]
                    ),

                "labour_release_date":
                    snapshot.iloc[0][
                        "labour_release_date"
                    ],

                "labour_reference_period":
                    snapshot.iloc[0][
                        "labour_reference_period"
                    ],
            }
        ]
    )

    # ---------------------------------------------------------
    # Optional internal feature snapshot
    #
    # API callers continue to receive exactly
    # the original public prediction fields.
    #
    # Explainability / persistence callers can
    # request the exact six model inputs.
    # ---------------------------------------------------------

    if include_features:
        for feature in FEATURES:
            result[
                feature
            ] = float(
                snapshot.iloc[0][
                    feature
                ]
            )

    return result


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--decision-date",
        required=True,
        help=(
            "RBA decision date "
            "in YYYY-MM-DD format."
        ),
    )

    parser.add_argument(
        "--horizon",
        required=True,
        type=int,
        choices=sorted(
            SUPPORTED_HORIZONS
        ),
    )

    args = parser.parse_args()

    result = predict_meeting(
        decision_date=pd.Timestamp(
            args.decision_date
        ),
        horizon=args.horizon,
    )

    print(
        result.to_string(
            index=False
        )
    )


if __name__ == "__main__":
    main()