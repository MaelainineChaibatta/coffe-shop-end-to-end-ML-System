

from src.coffee_shop import load_models
import pandas as pd 

def predict_all(feature_row : pd.DataFrame) -> dict:
    models = load_models()

    if not isinstance(feature_row ,pd.DataFrame):
        raise ValueError("feature row should be a pandas data frame")

    if len(feature_row) != 1:
        raise ValueError("feature row should contain exactly one row")

    expected_features = list(
        models["customers"].feature_names_in_
    )

    missing_features = [
        feature
        for feature in expected_features
        if feature not in feature_row.columns
    ]

    if missing_features:
        raise ValueError(
            f"missing features:{missing_features}"
        )

    model_input = feature_row[expected_features]

    customers_prediction = models["customers"].predict(
        model_input
    )[0] # retrieve the first prediction 

    profit_prediction = models["profit"].predict(
        model_input
    )[0] # retrieve the first prediction 

    coffee_prediction = models["coffee"].predict(
        model_input
    )[0] # retrieve the first prediction 

    return {
        "customers_next_days":max(
            0.0,
            float(customers_prediction)
        ),
        "profit_next_7_days":max(
            0.0,
            float(profit_prediction)
        ),
        "most_popular_coffee_next_7_days":str(
            coffee_prediction
        )        
    }





