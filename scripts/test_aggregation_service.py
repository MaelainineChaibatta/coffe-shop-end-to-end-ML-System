import pandas as pd 
from coffee_shop.aggregation_service import aggregate_day
from coffee_shop.constants import COFFEE_COLUMNS

daily_df = (
    pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_clean.csv",
    parse_dates=["date"]
    )
)

raw_df = (
    pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/raw/coffee_shop_transactions.csv",
    parse_dates=["date"]
    )
)

test_date = pd.Timestamp("2023-01-01")

day_transactions = (
    raw_df
    .loc[raw_df["date"] == test_date]
    .copy() # create a raw_df copy 
)

generated_day = aggregate_day(
    day_transactions
)

comparison_columns =  [
    "date",
    "total_customers",
    "total_transactions",
    "total_items_sold",
    "total_revenue",
    "total_cost",
    "total_profit",
    "day_of_week",
    "is_weekend",
    "temperature_c",
    "weather_condition",
    "is_holiday",
    "is_promotion_day",
    "promotion_type",
] + COFFEE_COLUMNS

reference_day = (
    daily_df
    .loc[daily_df["date"] == test_date]
    [comparison_columns]
    .reset_index(drop=True)
)

generated_day = (
    generated_day
    [comparison_columns]
    .reset_index(drop=True)
)

print("transactions selected:" ,len(day_transactions))
print("generated shape:" ,generated_day.shape)
print("reference shape:" ,reference_day.shape)

assert len(day_transactions) > 0
assert generated_day.shape == (1 ,29)
assert reference_day.shape ==(1 ,29)

pd.testing.assert_frame_equal(
    generated_day,
    reference_day,
    check_dtype=False,
    rtol=1e-9,
    atol=1e-9
)

print("aggregation test passed...")


















