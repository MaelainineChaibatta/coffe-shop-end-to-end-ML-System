

import mlflow
from pathlib import Path
import os 
from typing import Any
from functools import lru_cache

PROJECT_ROOT = Path(__file__).resolve().parents[2] # find the main dir

DEFAULT_TRACKING_URI = (
    f"sqlite:///{PROJECT_ROOT / 'mlflow.db'}"
)

MODELS_URIS = {
    "customers": (
        "models:/coffee-shop-customers-next-day"
        "@champion"
    ),
    "profit": (
        "models:/coffee-shop-profit-next-7-days"
        "@champion"
    ),
    "coffee": (
        "models:/coffee-shop-most-popular-coffee-next-7-days"
        "@champion"
    ),
}


def configure_mlflow() -> str:
    """
    Configure the MLflow tracking server.

    Locally, use the project's SQLite database.
    In Docker or GCP, MLFLOW_TRACKING_URI can override it.
    """
    tracking_uri = os.getenv(
        "MLFLOW_TRACKING_URI",
        DEFAULT_TRACKING_URI,
    )

    mlflow.set_tracking_uri(tracking_uri)

    return tracking_uri

def validate_feature_contract(
    models: dict[str ,Any]
) -> list[str] :
    """
    Verify that all three models expect the same features
    in the same order.
    """
    feauture_contracts = {}

    for model_name ,model in models.items():
        if not hasattr(model ,"feature_names_in_"):
            raise ValueError(
                f"{model_name} model does not contain feature_names_in_ "
            )

        feauture_contracts[model_name] = list(
            model.feature_names_in_
        )

    reference_features = feauture_contracts["customers"]

    for model_name ,model_features in feauture_contracts.items():
        if model_features != reference_features:
            raise ValueError(
                f"Feature contract mismatch for {model_name} model"
            )
        
    return reference_features

@lru_cache(maxsize=1)
def load_models()->dict[str ,Any]:
    """
    Load the champion version of all three registered
    production models.

    The cache prevents models from being loaded again
    for every API request.
    """
    configure_mlflow()

    models = {
        model_name : mlflow.sklearn.load_model(model_uri)
        for model_name ,model_uri in MODELS_URIS.items()
    }

    feature_columns = validate_feature_contract(models)

    if len(feature_columns) != 56 :
        raise ValueError(
            "the expected value(56) does not match with "
            f"{len(feature_columns)}"
        )

    return models
