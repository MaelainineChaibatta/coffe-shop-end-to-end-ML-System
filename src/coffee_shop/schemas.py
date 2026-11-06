from datetime import date, datetime

from pydantic import BaseModel, Field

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


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str


class TransactionResponse(BaseModel):
    transaction_id: str
    customer_id: str
    date: date
    year: int
    month: int
    day: int
    day_of_week: str
    is_weekend: int
    hour: int
    minute: int
    coffee_type: str
    quantity: int
    base_price: float
    unit_price: float
    discount_percentage: float
    final_unit_price: float
    order_revenue: float
    payment_method: str
    customer_type: str
    weather_condition: str
    temperature_c: float
    is_holiday: int
    is_promotion_day: int
    promotion_type: str
    ingredient_cost: float
    order_cost: float
    profit: float


class DailySummaryResponse(BaseModel):
    date: date
    total_customers: int
    total_transactions: int
    total_items_sold: int
    total_revenue: float
    total_cost: float
    total_profit: float
    day_of_week: str
    is_weekend: int
    temperature_c: float
    weather_condition: str
    is_holiday: int
    is_promotion_day: int
    promotion_type: str
    coffee_sales: dict[str, int]


class PredictionSnapshotResponse(PredictionResponse):
    as_of_date: date


class LiveMetricsResponse(BaseModel):
    date: date | None
    virtual_datetime: datetime | None
    simulation_status: str
    total_customers: int
    total_transactions: int
    total_items_sold: int
    total_revenue: float
    total_cost: float
    total_profit: float
    top_coffee: str | None
    coffee_sales: dict[str, int]


class SimulationStateResponse(BaseModel):
    id: int
    status: str
    current_datetime: datetime
    tick_seconds: float
    virtual_minutes_per_tick: int
    opening_hour: int
    closing_hour: int
    last_error: str | None


class SimulationSpeedRequest(BaseModel):
    tick_seconds: float | None = Field(default=None, gt=0, le=3600)
    virtual_minutes_per_tick: int | None = Field(default=None, ge=1, le=1440)







