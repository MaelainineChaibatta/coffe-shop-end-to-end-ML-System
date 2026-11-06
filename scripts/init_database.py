"""Apply migrations, seed historical days, and initialize worker state."""

from pathlib import Path

import pandas as pd
from alembic import command
from alembic.config import Config

from coffee_shop.database import create_database_engine, create_session_factory
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator
from coffee_shop.generator_worker import PeriodicGeneratorWorker
from coffee_shop.repository import CoffeeShopRepository
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    alembic_config = Config(PROJECT_ROOT / "alembic.ini")
    command.upgrade(alembic_config, "head")

    engine = create_database_engine()
    repository = CoffeeShopRepository(create_session_factory(engine))

    daily_history = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "coffee_shop_daily_clean.csv",
        parse_dates=["date"],
    )
    inserted_days = repository.seed_daily_history(daily_history)

    raw_history = pd.read_csv(
        PROJECT_ROOT / "data" / "raw" / "coffee_shop_transactions.csv",
        parse_dates=["date"],
    )
    generator = SyntheticTransactionGenerator(raw_history)
    orchestrator = DatabaseDayOrchestrator(repository)
    worker = PeriodicGeneratorWorker(repository, generator, orchestrator)
    state = worker.initialize_state()

    print(f"Historical days inserted: {inserted_days}")
    print(f"Simulation state: {state}")
    print("Database initialization completed.")


if __name__ == "__main__":
    main()

