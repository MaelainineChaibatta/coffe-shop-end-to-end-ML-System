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

initial_history_size = len(simulator.daily_history)
opening_hour = simulator.opening_hour
closing_hour = simulator.closing_hour

for _ in range(opening_hour ,closing_hour+1):
    simulator.advance_hour()

assert simulator.current_hour == 20
assert simulator.status == "running"
assert not simulator.current_day_transactions.empty

# Find the expected next available date independently.
expected_next_date = (
    raw_df.loc[
        raw_df["date"]>start_date,
        "date"
    ]
    .drop_duplicates()
    .sort_values()
    .iloc[0]
)

# Close the completed day.
result = simulator.close_current_day()

# The closed date should be the starting date.
assert result["closed_date"] == start_date.date().isoformat()

# History should contain one additional day.
assert len(simulator.daily_history) == initial_history_size + 1

# The new final row should represent the closed day.
assert simulator.daily_history["date"].iloc[-1] == start_date

# Predictions should have been generated and saved.
assert simulator.latest_predictions is not None

assert result["predictions"] == simulator.latest_predictions

expected_prediction_keys =  {
    "customers_next_day",
    "profit_next_7_days",
    "most_popular_coffee_next_7_days",
}

assert set(result["predictions"]) == expected_prediction_keys

# The simulator should now be prepared for the next day.
assert simulator.current_date == expected_next_date

assert result["next_date"] == expected_next_date.date().isoformat()
assert simulator.opening_hour == simulator.current_hour
assert simulator.status == "ready"
assert result["status"] == "ready"

# The old day's transaction buffer should now be empty,
# but its original columns must still exist.
assert simulator.current_day_transactions.empty 
assert list(simulator.current_day_transactions) == list(raw_df.columns)

print("simulator close-day test passed...")













