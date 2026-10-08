import hashlib

import joblib
import numpy as np
import pandas as pd

from mortgage_rate_watch.modeling.predict import (
    get_model_path,
)


EXPLANATION_FEATURES = [
    "bank_bill_spread",
    "bank_bill_change_5d",
    "bank_bill_change_20d",
    "unemployment_rate_sa",
    "unemployment_change_1m",
    "unemployment_change_3m",
]


def model_sha256(
    model_path,
) -> str:
    digest = hashlib.sha256()

    with open(model_path, "rb") as file:
        for chunk in iter(
            lambda: file.read(8192),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def build_prediction_explanation(
    row: pd.Series,
    horizon: int,
) -> dict:
    """
    Build a deterministic explanation for a forecast.

    Feature contributions are measured in logit-margin
    units comparing the predicted class with the
    second-most-probable class.

    Positive contribution:
        supports predicted class over runner-up.

    Negative contribution:
        supports runner-up over predicted class.
    """

    model_path = get_model_path(
        horizon
    )

    model = joblib.load(
        model_path
    )

    # The fitted model should know the exact
    # feature order it was trained with.
    if not hasattr(
        model,
        "feature_names_in_",
    ):
        raise ValueError(
            "Model does not expose "
            "feature_names_in_."
        )

    model_features = [
        str(feature)
        for feature
        in model.feature_names_in_
    ]

    if (
        model_features
        != EXPLANATION_FEATURES
    ):
        raise ValueError(
            "Model feature schema does not "
            "match explanation schema. "
            f"Model features: "
            f"{model_features}"
        )

    missing_features = [
        feature
        for feature
        in model_features
        if feature not in row.index
    ]

    if missing_features:
        raise ValueError(
            "Prediction result is missing "
            "explanation features: "
            f"{missing_features}"
        )

    feature_values = {
        feature: float(
            row[feature]
        )
        for feature
        in model_features
    }

    X = pd.DataFrame(
        [
            feature_values
        ],
        columns=model_features,
    )

    probabilities = (
        model.predict_proba(X)[0]
    )

    classes = [
        str(value)
        for value
        in model.classes_
    ]

    probability_by_class = dict(
        zip(
            classes,
            probabilities,
        )
    )

    predicted_class = str(
        row["prediction"]
    )

    model_prediction = classes[
        int(
            np.argmax(
                probabilities
            )
        )
    ]

    if (
        predicted_class
        != model_prediction
    ):
        raise ValueError(
            "Prediction result does not "
            "match loaded model output. "
            f"Result={predicted_class}, "
            f"model={model_prediction}"
        )

    ranked_classes = sorted(
        classes,
        key=lambda class_name: (
            probability_by_class[
                class_name
            ]
        ),
        reverse=True,
    )

    runner_up = ranked_classes[1]

    predicted_index = (
        classes.index(
            predicted_class
        )
    )

    runner_up_index = (
        classes.index(
            runner_up
        )
    )

    # Everything before the final estimator
    # is the fitted preprocessing pipeline.
    transformed = (
        model[:-1]
        .transform(X)
    )

    classifier = (
        model.steps[-1][1]
    )

    if not hasattr(
        classifier,
        "coef_",
    ):
        raise ValueError(
            "Final estimator does not "
            "expose coefficients."
        )

    coefficients = (
        classifier.coef_
    )

    intercepts = (
        classifier.intercept_
    )

    if (
        coefficients.shape[0]
        != len(classes)
    ):
        raise ValueError(
            "Unexpected classifier "
            "coefficient shape."
        )

    feature_margins = {}

    for index, feature in enumerate(
        model_features
    ):
        predicted_contribution = (
            transformed[0][index]
            * coefficients[
                predicted_index,
                index,
            ]
        )

        runner_up_contribution = (
            transformed[0][index]
            * coefficients[
                runner_up_index,
                index,
            ]
        )

        feature_margins[
            feature
        ] = float(
            predicted_contribution
            - runner_up_contribution
        )

    intercept_margin = float(
        intercepts[
            predicted_index
        ]
        - intercepts[
            runner_up_index
        ]
    )

    logit_margin = float(
        intercept_margin
        + sum(
            feature_margins.values()
        )
    )

    return {
        "model_artifact": (
            model_path.name
        ),
        "model_sha256": (
            model_sha256(
                model_path
            )
        ),
        "prediction": (
            predicted_class
        ),
        "runner_up": (
            runner_up
        ),
        "prediction_probability": float(
            probability_by_class[
                predicted_class
            ]
        ),
        "runner_up_probability": float(
            probability_by_class[
                runner_up
            ]
        ),
        "intercept_margin": (
            intercept_margin
        ),
        "logit_margin": (
            logit_margin
        ),
        "feature_values": (
            feature_values
        ),
        "feature_margins": (
            feature_margins
        ),
    }