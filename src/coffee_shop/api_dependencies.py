"""FastAPI dependencies shared by database-backed routes."""

from functools import lru_cache

from .database import get_session_factory
from .repository import CoffeeShopRepository


@lru_cache(maxsize=1)
def get_repository() -> CoffeeShopRepository:
    """Build one thread-safe repository around the process session factory."""
    return CoffeeShopRepository(get_session_factory())

