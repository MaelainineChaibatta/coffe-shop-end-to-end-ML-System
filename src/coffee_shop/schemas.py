

from pydantic import BaseModel

class PredictionRequest(BaseModel):
    features: dict[
        str ,
        int | float | str
    ]

class PredictionResponse(BaseModel):
    customers_next_day: float
    profit_next_7_days: float
    most_popular_coffee_next_7_days: str









