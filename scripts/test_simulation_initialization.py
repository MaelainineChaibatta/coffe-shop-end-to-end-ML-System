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

simulator = CoffeeShopSimulator(
    daily_history=daily_df,
    transactions=raw_df,
    start_date="2023-02-01",
    opening_hour=7,
    closing_hour=19
)

assert simulator.current_date == "2023-02-01"
assert simulator.current_hour == 7
assert simulator.opening_hour == 7
assert simulator.closing_hour == 19
assert simulator.status == "ready"
assert simulator.latest_predictions == None
assert simulator.current_day_transactions.empty == True

assert simulator.current_day_transactions.columns

























