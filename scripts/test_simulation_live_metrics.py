import pandas as pd 
import numpy as np 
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

metrics = simulator.get_live_metrics()

assert metrics["total_customers"] == 0
assert metrics["total_transactions"] == 0
assert metrics["total_revenue"] == 0.0 
assert metrics["total_cost"] == 0.0 

assert metrics["top_coffee"] is None 
assert metrics["coffee_sales"] == {}
assert metrics["status"] == "ready" 
assert metrics["total_items_sold"] == 0

assert metrics["total_profit"] == 0.0 
assert metrics["next_hour_to_process"] == 7
assert metrics["date"] == start_date.date().isoformat()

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

assert first_result["processed_hour"] == 7
assert first_result["next_hour"] == 8 
assert first_result["transactions_added"] == len(expected_hour_7)

metrics = simulator.get_live_metrics() 

assert metrics["status"] == "running"
assert metrics["next_hour_to_process"] == 8 

assert metrics["total_customers"] == int(
    expected_hour_7["customer_id"].nunique()
)
assert metrics["total_transactions"] == int(
    expected_hour_7["transaction_id"].nunique()
)
assert metrics["total_items_sold"] == int(
    expected_hour_7["quantity"].sum()
)
assert np.isclose(
    metrics["total_revenue"],
    expected_hour_7["order_revenue"].sum()
)
assert np.isclose(
    metrics["total_cost"],
    expected_hour_7["order_cost"].sum()
)
assert np.isclose(
    metrics["total_profit"],
    expected_hour_7["profit"].sum()
)
assert metrics["date"] == start_date.date().isoformat()
assert first_result["cumulative_transactions"] == len(expected_hour_7)

# Calculate the expected quantity sold for each coffee.
expected_coffee_totals = (
    expected_hour_7
    .groupby("coffee_type")["quantity"]
    .sum()
    .sort_values(ascending=False)
)

# Convert the expected coffee totals into a dictionary.
expected_coffee_sales = {
    str(coffee):int(quantity)
    for coffee ,quantity in expected_coffee_totals.items()
}

assert metrics["coffee_sales"] == expected_coffee_sales

# The first coffee is the most sold because totals are sorted descending.
assert metrics["top_coffee"] == str(
    expected_coffee_totals.index[0]
)

print("test passed...")










