

import mlflow
from pathlib import Path
import os 
from typing import Any
from functools import lru_cache

PROJECT_ROOT = Path(__file__).resolve().parents[2] # find the main dir

MODELS_URIS = {
    "customers": (
        "models:/coffee-shop-customers-next-day"
        "@champion"
    ),
    "profit": (
        "models:/coffee-shop-profit-next-7-days"
        "@champion"
    ),
    "coffee": (
        "models:/coffee-shop-most-popular-coffee-next-7-days"
        "@champion"
    ),
}


def load_models():
    pass



