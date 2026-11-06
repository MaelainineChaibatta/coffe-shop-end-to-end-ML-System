COFFEE_COLUMNS = [
    "Affogato",
    "Americano",
    "Caffè Latte",
    "Caffè Mocha",
    "Café au Lait",
    "Cappuccino",
    "Cold Brew",
    "Cortado",
    "Espresso",
    "Flat White",
    "Frappé",
    "Iced Coffee",
    "Irish Coffee",
    "Macchiato",
    "Turkish Coffee"
]


# Canonical transaction contract shared by the generator, database,
# aggregation service, and API. Keeping the order stable makes DataFrame
# comparisons and database round-trips deterministic.
TRANSACTION_COLUMNS = [
    "transaction_id",
    "customer_id",
    "date",
    "year",
    "month",
    "day",
    "day_of_week",
    "is_weekend",
    "hour",
    "minute",
    "coffee_type",
    "quantity",
    "base_price",
    "unit_price",
    "discount_percentage",
    "final_unit_price",
    "order_revenue",
    "payment_method",
    "customer_type",
    "weather_condition",
    "temperature_c",
    "is_holiday",
    "is_promotion_day",
    "promotion_type",
    "ingredient_cost",
    "order_cost",
    "profit",
]




















