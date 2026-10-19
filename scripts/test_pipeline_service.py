import pandas as pd 
from coffee_shop.pipeline_service import (
    process_closed_day
)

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

test_date = pd.Timestamp("2023-02-01")

daily_history = (
    daily_df # one row per date
    .loc[daily_df["date"] < test_date] #for boolean conditions
    .copy()
)
day_transactions = (
    raw_df # individual transactions
    .loc[raw_df["date"]== test_date]
    .copy()
)

result = process_closed_day(daily_history ,day_transactions)
daily_summary = result["daily_summary"]
updated_history = result["updated_history"]
predictions = result["predictions"]

reference_day = (
    daily_df
    .loc[daily_df["date"] == test_date] # select the row where date match the test date 
    [daily_summary.columns] # display only the cols inside daily_summary that are also in daily_df
    .reset_index(drop=True)
)

daily_summary = daily_summary.reset_index(drop=True)

assert len(day_transactions) > 0
assert daily_summary.shape == (1 ,29)
assert len(updated_history) == (
    len(daily_history) + 1
)
assert updated_history["date"].iloc[-1] == test_date

assert "customers_next_day" in predictions
assert "profit_next_7_days" in predictions
assert "most_popular_coffee_next_7_days" in predictions

pd.testing.assert_frame_equal(
    daily_summary,
    reference_day,
    check_dtype=False,
    rtol=1e-9,
    atol=1e-9
)

print("Pipeline service test passed...")


















