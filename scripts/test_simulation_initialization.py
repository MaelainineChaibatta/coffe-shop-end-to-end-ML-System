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

assert simulator.current_date == start_date

assert simulator.current_hour == 7
assert simulator.opening_hour == 7
assert simulator.closing_hour == 19

assert simulator.status == "ready"
assert simulator.latest_predictions is None
assert simulator.current_day_transactions.empty 

assert list(
    simulator.current_day_transactions.columns
) == list(
    raw_df.columns
)

assert (
    simulator.daily_history["date"] < start_date
).all() # return true only if the conditions is respected 

assert len(simulator.daily_history) >= 30 # verify at least 30 previous days available

expected_sorted_transactions = (
    simulator.transactions
    .sort_values(
        [
            "date",
            "hour",
            "minute"
        ]
    )
    .reset_index(drop=True)
)

pd.testing.assert_frame_equal(
    simulator.transactions,
    expected_sorted_transactions,
    check_dtype=False # ignore harmless type differences
)

print("Simulator initialization test passed...")




















