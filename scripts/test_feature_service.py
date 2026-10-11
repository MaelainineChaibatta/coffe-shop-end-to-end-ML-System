import pandas as pd 
from coffee_shop.feature_service import build_latest_feature_row
from coffee_shop.model_service import load_models

clean_df = pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_clean.csv",
    parse_dates=["date"]
) 

reference_df = pd.read_csv(
    "/home/ch/projects/ML_coffeshop_system/data/processed/coffee_shop_daily_features.csv",
    parse_dates=["date"]
)

last_row_ref = reference_df.tail(1)

generated_row = build_latest_feature_row(clean_df)

models = load_models()

excepted_features = list(
    models["customers"].feature_names_in_
)

reference_row = (
    reference_df
    .tail(1)
    [excepted_features]
    .reset_index(drop=True)
)

generated_row = generated_row.reset_index(
    drop=True
)

print("generated shape:" ,generated_row.shape)
print("reference shape:" ,reference_row.shape)

assert generated_row.shape == (1 ,56)
assert reference_row.shape == (1 ,56)

pd.testing.assert_frame_equal(
    generated_row,
    reference_row,
    check_dtype=False,
    rtol=1e-9,
    atol=1e-9,
)

print("features test passed...")


















