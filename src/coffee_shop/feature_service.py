import pandas as pd
import numpy as np 
from .model_service import load_models

COFFEE_COLUMNS = [
    "Affogato",
    "Americano",
    "Caffè Latte",
    "Caffè Mocha",
    "Café au Lait",
    "Cappuccino",
    "Cold Brew",
    "Cortado",
    "Espresso",
    "Flat White",
    "Frappé",
    "Iced Coffee",
    "Irish Coffee",
    "Macchiato",
    "Turkish Coffee"
]

REFERENCE_DATE = pd.Timestamp("2023-01-01")

# The function guarantees:
#- The input is a DataFrame.
#- A date column exists.
#- Dates are valid.
#- Dates are chronologically sorted.
#- One row represents one day.
#- At least 30 days are available for rolling calculations.

def build_latest_feature_row(
    daily_history:pd.DataFrame,
)->pd.DataFrame:
    
    if not isinstance(daily_history,pd.DataFrame):
        raise TypeError(
            "daily_history must be a pandas DataFrame."
        )
    
    if "date" not in daily_history.columns :
        raise ValueError(
            "daily_history must contain a date column."
        )

    history = daily_history.copy()
    history["date"] = pd.to_datetime(
        history["date"]
    )

    if history["date"].isna().any():
        raise ValueError(
            "The date column contains missing or invalid dates."
        )

    history =  (
    history # select data
    .sort_values("date") # sort by date
    .reset_index(drop=True)
    )

    if history["date"].duplicated().any():
        raise ValueError(
            "daily_history contains duplicate dates."
        )

    if len(history) < 30:
        raise ValueError(
            "At least 30 days of history are required."
        )

    if "total_customers" not in history.columns:
        raise ValueError(
            "total_customers column is missing"
        )
    
    history["customers_lag_1"] = (
    history["total_customers"]
    .shift(1) 
    )

    history["customers_lag_7"] = (
    history["total_customers"]
    .shift(7) 
    )

    history["customers_rolling_mean_7"] = (
    history["total_customers"]
    .rolling(window=7)
    .mean()
    )

    history["customers_rolling_mean_30"] = (
    history["total_customers"]
    .rolling(window=30)
    .mean()
    )

    if "total_profit" not in history.columns:
        raise ValueError(
            "total_profit column is missing."
        )
    
    history["profit_lag_1"] = (
    history["total_profit"]
    .shift(1)
    )

    history["profit_lag_7"] = (
    history["total_profit"]
    .shift(7)
    )

    history["profit_rolling_mean_7"] = (
    history["total_profit"]
    .rolling(window=7)
    .mean()
    )

    history["profit_rolling_mean_30"] = (
    history["total_profit"]
    .rolling(window=30)
    .mean()
    )

    for coffee in COFFEE_COLUMNS:
        if coffee not in history.columns:
            raise ValueError(
                f"{coffee} is not in history"
            )
        history[f"{coffee}_rolling_sum_7"] = (
        history[coffee]   # select the col
        .rolling(window=7)  # the 7 days window
        .sum()              # sum the coffee quantity within the window
    )

    history["month"] = history["date"].dt.month
    history["day_of_year"] = history["date"].dt.day_of_year

    history["time_index"] = (
    history["date"] - REFERENCE_DATE
    ).dt.days

    history["day_of_sin"] = np.sin(2*np.pi * history["day_of_year"] / 365.25)
    history["day_of_cos"] = np.cos(2*np.pi * history["day_of_year"] / 365.25)

    models = load_models()
    expected_features = models["customers"].feature_names_in_

    



    return history
    






















