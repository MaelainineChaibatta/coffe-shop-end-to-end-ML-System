from pydantic import BaseModel ,Field

class PredictionRequest(BaseModel):
    features: dict[
        str ,
        int | float | str
    ]

class PredictionResponse(BaseModel):
    customers_next_day: float
    profit_next_7_days: float
    most_popular_coffee_next_7_days: str

class DailyHistoryRequest(BaseModel):
    daily_history: list[
        dict[str,
            str|int|float
        ]
    ]=Field(
        ..., # make the daily history required 
        min_length=30,
    )







