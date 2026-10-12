import pandas as pd
import requests 
import json 

clean_df =( 
    pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_clean.csv",
    parse_dates=["date"]
    )
)

latest_history = (
    clean_df
    .sort_values("date")
    .tail(30)
)

history_records = json.loads(
    latest_history.to_json(
        orient="records",
        date_format="iso"
    ) # make a list of dicts
)

request_body = {
    "daily_history":history_records
}

response = requests.post(
    "http://127.0.0.1:8000/predict/from-history",
    json=request_body,
    timeout=30,
)

print("status code:" ,response.status_code)
print("response:" ,response.json())

assert response.status_code == 200

prediction = response.json()

assert "customers_next_day" in prediction 
assert "profit_next_7_days" in prediction
assert "most_popular_coffee_next_7_days" in prediction

print("test passed...")



















