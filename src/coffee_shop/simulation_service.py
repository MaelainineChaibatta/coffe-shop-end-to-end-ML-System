import pandas as pd

class CoffeeShopSimulator():

    def __init__(self,
        transactions:pd.DataFrame,
        daily_history:pd.DataFrame,
        start_date:str | pd.Timestamp,
        opening_hour:int =7,
        closing_hour:int =19
    ):
        if not isinstance(transactions ,pd.DataFrame):
            raise TypeError("Transactions must be a pandas dataframe")
        if not isinstance(daily_history ,pd.DataFrame):
            raise TypeError("Daily history must be a pandas dataframe")
        
        required_transaction_columns = {
            "date",
            "hour",
            "minute"
        }
        missing_columns = sorted(
            required_transaction_columns
            - set(transactions.columns)
        )
        if missing_columns:
            raise ValueError(f"Missing transaction columns: {missing_columns}")

        if "date" not in daily_history.columns:
            raise ValueError("Daily history must contain a date column")

        if not (0 <= opening_hour < closing_hour <= 23):
            raise ValueError("Invalid opening and closing hours")

        prepared_transactions = transactions.copy()
        prepared_transactions["date"] = (
            pd.to_datetime(
                prepared_transactions["date"],
                errors="coerce"                # invalide date to NAT
            )
            .dt.normalize() # set time to 00:00:00
        ) 

        prepared_history = daily_history.copy()
        prepared_history["date"] = (
            pd.to_datetime(
                prepared_history["date"],
                errors="coerce"                # invalide date to NAT
            )
            .dt.normalize() # set time to 00:00:00
        ) 

        current_date = pd.to_datetime(
            start_date,
            errors="coerce"
        )
        if pd.isna(current_date):
            raise ValueError("start date is invalid")
        current_date = current_date.normalize()

        if not(
            prepared_transactions["date"]
            .eq(current_date)
            .any()
        ):
            raise ValueError("start date does not exist in transactions")

        prepared_transactions = (
            prepared_transactions
            .sort_values(
                [
                    "date",
                    "hour",
                    "minute"
                ]
            )
            .reset_index(drop=True)
        )

        prepared_history = (
            prepared_history
            .loc[
                prepared_history["date"] < current_date
            ]
            .sort_values("date")
            .reset_index(drop=True)
        )

        if len(prepared_history) < 30:
            raise ValueError("at least 30 previous days are required")

        self.transactions = prepared_transactions
        self.daily_history = prepared_history

        self.current_date = current_date
        self.current_hour = opening_hour

        self.opening_hour = opening_hour
        self.closing_hour = closing_hour

        self.current_day_transactions = (
            prepared_transactions
            .iloc[0:0]
            .copy()
        )

        self.latest_predictions = None
        self.status = "ready"


    def advance_hour(self) -> dict:
        if self.current_hour > self.closing_hour:
            raise ValueError("the current hour should not be greater than the closing hour")
        
        processed_hour = self.current_hour

        hourly_mask = (
            (self.transactions["date"] == self.current_date) 
            &
            (self.transactions["hour"] == processed_hour)
        )

        hourly_transactions = (
            self.transactions
            .loc[hourly_mask]
            .copy()
        )

        self.current_day_transactions = pd.concat(
            [
                self.current_day_transactions,
                hourly_transactions
            ],
            ignore_index=True
        )

        self.status = "running"
        self.current_hour += 1

        return {
            "date":self.current_date,
            "processed_hour":processed_hour,
            "transactions_added":len(hourly_transactions),
            "cumulative_transactions":len(self.current_day_transactions),
            "next_hour":self.current_hour
        }



        
        














