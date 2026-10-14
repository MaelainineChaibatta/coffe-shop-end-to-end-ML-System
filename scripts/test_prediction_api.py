import json 
import pandas as pd 
import requests
from coffee_shop.model_service import load_models

df = pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_features.csv",
    parse_dates=["date"]
) 

models = load_models()

features = list(models["customers"].feature_names_in_)

latest_row =( 
    df
    .dropna(
        subset=features
    )
    .tail(1)
)

feature_playload = json.loads(
    latest_row[features].to_json(
        orient="records" # convert each row of the data to a dict
    )
)[0] # take the first element because the result is a list of dict 

request_body = {
    "features":feature_playload
}

response = requests.post(
    "http://127.0.0.1:8000/predict",
    json=request_body,
    timeout=30
)

assert response.status_code == 200

print("sending request to the API...")
print("status code:",response.status_code)
print("response:",response.json())
print("test passed!")





















