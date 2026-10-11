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
"""
Input:
It receives a DataFrame containing at least 30 days of daily data, including:
- Date
- Total customers
- Total profit
- Revenue, cost and transaction totals
- Weather and promotion information
- Quantity sold for each of the 15 coffees

The function:
1. Validates that the input is a DataFrame.
2. Checks that dates exist and are valid.
3. Sorts the dates from oldest to newest.
4. Rejects duplicate dates.
5. Requires at least 30 days of history.
6. Creates historical features:
   - Customers one and seven days ago
   - Customer averages over 7 and 30 days
   - Profit one and seven days ago
   - Profit averages over 7 and 30 days
   - Seven-day sales totals for every coffee
7. Creates calendar features:
   - Month
   - Day of year
   - Number of days since January 1, 2023
   - Annual sine and cosine features
8. Retrieves the model’s exact 56-feature contract.
9. Checks that every required feature exists and has a value.
10. Selects only the latest day.
"""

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
    expected_features = list(
        models["customers"].feature_names_in_
    )

    missing_features = [
        feature for feature in expected_features
        if feature not in history.columns
    ]

    if missing_features:
        raise ValueError(
            f"missing required features:{missing_features}"
        )

    latest_row = history.tail(1)

    latest_missing_mask = (
        latest_row[expected_features]
        .isna()
        .any()
    ) # names of cols that have at least one nan val

    features_with_missing_values = (
        latest_missing_mask[latest_missing_mask] # keep only col with missing val
        .index
        .tolist() 
    ) # list of cols having at least one missing val

    if features_with_missing_values:
        raise ValueError(
            "the latest row contains missing values for:"
            f"{features_with_missing_values}"
        )

    return latest_row[expected_features].copy()
    






















