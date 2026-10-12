import pandas as pd 

REQUIRED_TRANSACTION_COLUMNS = [
    "date",
    "customer_id",
    "transaction_id",
    "quantity",
    "order_revenue",
    "order_cost",
    "profit",
]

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
    }

    return pd.DataFrame(
        [daily_summary]
    )

    




