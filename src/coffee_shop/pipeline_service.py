import pandas as pd
from .aggregation_service import aggregate_day
from .feature_service import build_latest_feature_row
from .prediction_service import predict_all

""" 
function args:

daily_history: 
All completed daily rows before the new day One row per day, with the 29 base columns

day_transactions: 
All individual transactions from the newly completed day

workflow of the function below:

day_transactions
      ↓
aggregate_day()
      ↓
new daily row
      +
previous daily_history
      ↓
updated history
      ↓
build_latest_feature_row()
      ↓
predict_all()
      ↓
daily summary + updated history + predictions

"""
def process_closed_day(
    daily_history:pd.DataFrame,
    day_transactions:pd.DataFrame
)->dict:
    if not isinstance(daily_history ,pd.DataFrame):
        raise TypeError("the daily_history should be a dataframe")
    
    if not isinstance(day_transactions ,pd.DataFrame):
        raise TypeError("the day_transactions should be a dataframe")

    if daily_history.empty:
        raise ValueError("daily_history can not be empty")

    if "date" not in daily_history.columns:
        raise ValueError("daily_history must contain a date column")

    history = daily_history.copy()

    history["date"] = (
        pd.to_datetime(
            history["date"],
            errors="coerce"
        )
        .dt.normalize()
    )

    if history["date"].isna().any():
        raise ValueError("daily_history contains invalid dates")

    daily_summary = aggregate_day(
        day_transactions
    )

    new_date = daily_summary["date"].iloc[0] # grab the first date
    if (history["date"] == new_date).any():
        raise ValueError(f"the date {new_date.date()} already exists")

    latest_history_date = history["date"].max()
    if new_date <= latest_history_date:
        raise ValueError("the new date must be later than the latest history date") 

    updated_history = pd.concat(
        [
            history,
            daily_summary,
        ],
        ignore_index=True
    )

    feature_row = build_latest_feature_row(updated_history)

    predictions = predict_all(feature_row)

    return {
        "daily_summary":daily_summary,
        "updated_history":updated_history,
        "predictions": predictions
    }






























