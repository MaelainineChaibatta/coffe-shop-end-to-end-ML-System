import pandas as pd 
from coffee_shop.simulation_service import CoffeeShopSimulator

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

start_date = pd.Timestamp("2023-02-01")

simulator = CoffeeShopSimulator(
    daily_history=daily_df,
    transactions=raw_df,
    start_date=start_date,
    opening_hour=7,
    closing_hour=19
)

expected_hour_7 = (
    raw_df
    .loc[
        (
            raw_df["date"] ==  start_date
        )
        &
        (
            raw_df["hour"] == 7
        )
    ]
    .sort_values(
        [
            "date",
            "hour",
            "minute"
        ]
    )
    .reset_index(drop=True)
)

# process hour 7
first_result = simulator.advance_hour()

assert first_result["date"] == start_date
assert first_result["processed_hour"] == 7
assert first_result["next_hour"] == 8

# they are the same because it is the first hour of the day
assert first_result["transactions_added"] == len(expected_hour_7)
assert first_result["cumulative_transactions"] == len(expected_hour_7)

assert simulator.current_hour == 8 # see if we moved to the next hour 7+1 H
assert simulator.status == "running" # see the object stat

actual_hour_7 = (
    simulator.current_day_transactions
    .reset_index(drop=True)
)

pd.testing.assert_frame_equal(
    actual_hour_7,
    expected_hour_7,
    check_dtype=False
)

# Select the transactions expected during hour 8.
expected_hour_8 = (
    raw_df
    .loc[
        (
            raw_df["date"] ==  start_date
        )
        &
        (
            raw_df["hour"] == 8
        )
    ]
    .sort_values(
        [
            "date",
            "hour",
            "minute"
        ]
    )
    .reset_index(drop=True)
)

# process hour 8
second_result = simulator.advance_hour()

expected_cumulative = pd.concat(
    [
        expected_hour_7,
        expected_hour_8
    ],
    ignore_index=True
)

assert second_result["date"] == start_date
assert second_result["processed_hour"] == 8
assert second_result["next_hour"] == 9

assert second_result["transactions_added"] == len(expected_hour_8)
assert second_result["cumulative_transactions"] == len(expected_cumulative)

assert simulator.current_hour == 9
assert simulator.status == "running"

actual_cumulative = (
    simulator.current_day_transactions
    .reset_index(drop=True)
)

pd.testing.assert_frame_equal(
    actual_cumulative,
    expected_cumulative,
    check_dtype=False
)

print("advance-hour test passed...")





