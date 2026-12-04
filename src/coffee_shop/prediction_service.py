from time import perf_counter
from typing import Any
import pandas as pd
from .model_service import load_models
from .monitoring import record_model_prediction

def _predict_with_monitoring(
    *,
    model_name:str,
    model:Any,
    model_input:pd.DataFrame,
)->Any:
    """
    Run one model and record its Prometheus metrics.

    This helper records:

    - Whether prediction succeeded or failed.
    - How long prediction took.

    The leading underscore in the function name means that this
    function is intended for internal use inside this module.
    """
    # Start a high-precision timer immediately before prediction.
    start_time = perf_counter()
    status = "error"
    try:
        # Scikit-learn returns an array because it can predict
        # multiple rows. We supplied one row, so take element zero.
        prediction = model.predict(model_input)[0]
        status = "success"

        return prediction
    
    finally:
        duration_seconds = perf_counter()-start_time

        record_model_prediction(
            model_name=model_name,
            status=status,
            duration_seconds=duration_seconds
        )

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

    customers_prediction = _predict_with_monitoring(
        model_name="customers",
        model=models["customers"],
        model_input=model_input
    )

    profit_prediction =  _predict_with_monitoring(
        model_name="profit",
        model=models["profit"],
        model_input=model_input
    )

    coffee_prediction =  _predict_with_monitoring(
        model_name="coffee",
        model=models["coffee"],
        model_input=model_input
    )

    return {
        "customers_next_day":max(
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

if __name__ == "__main__":
    df = pd.read_csv(
        "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_features.csv",
        parse_dates=["date"]
    ) 

    models = load_models()

    print(models["customers"].feature_names_in_)
    features = list(models["customers"].feature_names_in_)

    latest_row =( 
        df
        .dropna(
        subset=features
        )
        .tail(1)
    )

    print(latest_row["date"])
    prediction_date = latest_row["date"].iloc[0]

    prediction = predict_all(latest_row)

    print("prediction date:",prediction_date)
    print("input shape:" ,latest_row[features].shape)
    print("prediction made by the model:" ,prediction)


