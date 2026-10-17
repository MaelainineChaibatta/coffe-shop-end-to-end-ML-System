import pandas as pd 
from .constants import COFFEE_COLUMNS

REQUIRED_TRANSACTION_COLUMNS = {
    "date",
    "customer_id",
    "transaction_id",
    "quantity",
    "order_revenue",
    "order_cost",
    "profit",
    "day_of_week",
    "is_weekend",
    "temperature_c",
    "weather_condition",
    "is_holiday",
    "is_promotion_day",
    "promotion_type",
    "coffee_type"
}

def get_daily_value(
        series:pd.Series,
        column_name:str,
):
    modes = (
        series
        .dropna()
        .mode()
    )

    if modes.empty == True:
        raise ValueError(f"no usable value exists for {column_name}")

    return modes.iloc[0] # take the first most frequent value from the serie


def aggregate_day(
    transactions:pd.DataFrame
)->pd.DataFrame:
    if not isinstance(transactions ,pd.DataFrame):
        raise TypeError("transaction must be a dataframe")

    if transactions.empty:
        raise ValueError("transactions can not be empty")
    
    missing_col = sorted(
        REQUIRED_TRANSACTION_COLUMNS
        -set(transactions.columns)
    )

    if missing_col:
        raise ValueError(f"missing transaction columns:{missing_col}")

    daily_transactions = transactions.copy()

    daily_transactions["date"] = (
        pd.to_datetime(
            daily_transactions["date"],
            errors="coerce"
        )
        .dt.normalize() # delete the time only
    )

    if daily_transactions["date"].isna().any():
        raise ValueError("the date column contain invalid dates")

    if daily_transactions["date"].nunique() != 1:
        raise ValueError("aggregate_day accepts exactly one date")

    daily_summary = {
        "date":daily_transactions["date"].iloc[0],
        "total_customers":daily_transactions["customer_id"].nunique(),
        "total_transactions":daily_transactions["transaction_id"].nunique(),
        "total_items_sold":daily_transactions["quantity"].sum(),
        "total_revenue":daily_transactions["order_revenue"].sum(),
        "total_cost":daily_transactions["order_cost"].sum(),
        "total_profit":daily_transactions["profit"].sum(),

        "day_of_week":get_daily_value(
            daily_transactions["day_of_week"], "day_of_week"
        ),
        "is_weekend":get_daily_value(
            daily_transactions["is_weekend"], "is_weekend"
        ),
        "temperature_c":get_daily_value(
            daily_transactions["temperature_c"], "temperature_c"
        ),
        "weather_condition":get_daily_value(
            daily_transactions["weather_condition"], "weather_condition"
        ),
        "is_holiday":get_daily_value(
            daily_transactions["is_holiday"], "is_holiday"
        ),
        "is_promotion_day":get_daily_value(
            daily_transactions["is_promotion_day"], "is_promotion_day"
        ),
        "promotion_type":get_daily_value(
            daily_transactions["promotion_type"], "promotion_type"
        ),
    }

    coffee_totals = (
        daily_transactions
        .groupby("coffee_type")["quantity"]
        .sum()
    )

    for coffee in COFFEE_COLUMNS:
        # the coffe quantity sold that day if none retun 0
        daily_summary[coffee] = coffee_totals.get(coffee ,0)

    return pd.DataFrame(
        [daily_summary]
    )





    




