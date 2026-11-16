"""Black-box integration test using PostgreSQL, Alembic and real HTTP.

This validates the production-like path:

    worker -> PostgreSQL -> aggregation -> ML predictions
           -> Uvicorn/FastAPI -> real HTTP responses

The script creates and resets only ``coffee_shop_integration_test``.
It never changes the development database configured in ``DATABASE_URL``.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime, time as datetime_time, timedelta
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_NAME = "coffee_shop_integration_test"
BASE_URL = "http://127.0.0.1:8011"


# Reuse local credentials without putting secrets in this test file.
load_dotenv(PROJECT_ROOT / ".env")
development_database_url = os.getenv("DATABASE_URL")
if not development_database_url:
    raise RuntimeError("DATABASE_URL is missing from the local .env file")

development_url = make_url(development_database_url)
if development_url.get_backend_name() != "postgresql":
    raise RuntimeError("DATABASE_URL must point to PostgreSQL")

# Reuse the host, port and credentials, changing only the database name.
test_url_object = development_url.set(database=TEST_DATABASE_NAME)
test_database_url = test_url_object.render_as_string(hide_password=False)

# Strong guards protect the development database from cleanup operations.
if test_url_object.database != TEST_DATABASE_NAME:
    raise RuntimeError("Refusing to run without the dedicated test database")
if test_url_object.database == development_url.database:
    raise RuntimeError("The test database must differ from the development database")


def ensure_test_database_exists(url: URL) -> None:
    """Create the dedicated database when it does not exist yet."""

    # CREATE DATABASE must run outside a transaction, so connect to the
    # PostgreSQL maintenance database with AUTOCOMMIT enabled.
    admin_engine = create_engine(
        url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    try:
        with admin_engine.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE_NAME},
            )
            if exists is None:
                # Safe because the identifier is a fixed constant above.
                connection.exec_driver_sql(
                    f'CREATE DATABASE "{TEST_DATABASE_NAME}"'
                )
    finally:
        admin_engine.dispose()


def run_alembic(*arguments: str) -> None:
    """Run an Alembic command against only the integration database."""

    environment = os.environ.copy()
    environment["DATABASE_URL"] = test_database_url
    environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")

    subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(PROJECT_ROOT / "alembic.ini"),
            *arguments,
        ],
        cwd=PROJECT_ROOT,
        env=environment,
        check=True,
    )


def stop_server(server: subprocess.Popen | None) -> None:
    """Stop Uvicorn cleanly, using kill only if shutdown times out."""

    if server is None or server.poll() is not None:
        return
    server.terminate()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=5)


# Project modules must see the test URL from their first import.
os.environ["DATABASE_URL"] = test_database_url

from coffee_shop.database import (  # noqa: E402
    create_database_engine,
    create_session_factory,
)
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator  # noqa: E402
from coffee_shop.generator_worker import PeriodicGeneratorWorker  # noqa: E402
from coffee_shop.repository import CoffeeShopRepository  # noqa: E402
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator  # noqa: E402


server_process: subprocess.Popen | None = None
engine = None
schema_created = False

try:
    # ------------------------------------------------------------------
    # 1. Rebuild the schema through the real migration history
    # ------------------------------------------------------------------
    ensure_test_database_exists(test_url_object)

    # Destructive only inside the strictly guarded integration database.
    run_alembic("downgrade", "base")
    run_alembic("upgrade", "head")
    schema_created = True

    # ------------------------------------------------------------------
    # 2. Create the PostgreSQL repository and seed model history
    # ------------------------------------------------------------------
    engine = create_database_engine(test_database_url)
    repository = CoffeeShopRepository(create_session_factory(engine))
    assert repository.ping() is True

    daily_df = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "coffee_shop_daily_clean.csv",
        parse_dates=["date"],
    )
    raw_df = pd.read_csv(
        PROJECT_ROOT / "data" / "raw" / "coffee_shop_transactions.csv",
        parse_dates=["date"],
    )

    historical_seed = (
        daily_df.sort_values("date").reset_index(drop=True).tail(40).copy()
    )
    assert repository.seed_daily_history(historical_seed) == 40
    assert len(repository.get_daily_history()) == 40

    # ------------------------------------------------------------------
    # 3. Generate and close one full virtual day in PostgreSQL
    # ------------------------------------------------------------------
    generator = SyntheticTransactionGenerator(raw_df, seed=42)
    orchestrator = DatabaseDayOrchestrator(repository)
    worker = PeriodicGeneratorWorker(repository, generator, orchestrator)

    generated_date = historical_seed["date"].max().date() + timedelta(days=1)
    expected_start = datetime.combine(
        generated_date,
        datetime_time(hour=7),
    )

    initialized_state = worker.initialize_state(
        tick_seconds=0.5,
        virtual_minutes_per_tick=15,
        opening_hour=7,
        closing_hour=19,
    )
    assert initialized_state["status"] == "paused"
    assert initialized_state["current_datetime"] == expected_start
    assert worker.start()["status"] == "running"

    closing_tick = None
    inserted_transaction_count = 0

    # 07:00 to 20:00 takes 52 fifteen-minute ticks. The limit prevents
    # an infinite test if closing logic regresses.
    for _ in range(60):
        tick_result = worker.run_tick()
        inserted_transaction_count += tick_result["transactions_inserted"]
        if tick_result["day_closed"] is True:
            closing_tick = tick_result
            break

    assert closing_tick is not None
    assert closing_tick["day_closed"] is True
    assert inserted_transaction_count > 0
    assert closing_tick["close_result"]["closed_date"] == generated_date.isoformat()

    stored_transactions = repository.get_transactions_for_date(generated_date)
    assert len(stored_transactions) == inserted_transaction_count
    assert not stored_transactions.empty
    assert stored_transactions["transaction_id"].is_unique

    stored_history = repository.get_daily_history()
    assert len(stored_history) == 41
    assert pd.to_datetime(stored_history.iloc[-1]["date"]).date() == generated_date

    prediction_columns = [
        "customers_next_day",
        "profit_next_7_days",
        "most_popular_coffee_next_7_days",
    ]
    latest_prediction = repository.get_latest_prediction()
    assert latest_prediction is not None
    assert latest_prediction["as_of_date"] == generated_date
    for column in prediction_columns:
        assert latest_prediction[column] is not None

    expected_next_start = datetime.combine(
        generated_date + timedelta(days=1),
        datetime_time(hour=7),
    )
    current_state = repository.get_simulation_state()
    assert current_state is not None
    assert current_state["current_datetime"] == expected_next_start

    print("Real PostgreSQL generation and prediction passed.")

    # ------------------------------------------------------------------
    # 4. Start the actual ASGI server in a separate process
    # ------------------------------------------------------------------
    api_environment = os.environ.copy()
    api_environment["DATABASE_URL"] = test_database_url
    api_environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")

    server_process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "coffee_shop.api:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8011",
        ],
        cwd=PROJECT_ROOT,
        env=api_environment,
    )

    # Wait up to 15 seconds for real HTTP readiness.
    for _ in range(60):
        if server_process.poll() is not None:
            raise RuntimeError("Uvicorn exited before becoming healthy")
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=1)
            if response.status_code == 200:
                break
        except requests.ConnectionError:
            pass
        time.sleep(0.25)
    else:
        raise RuntimeError("Uvicorn did not become healthy within 15 seconds")

    # ------------------------------------------------------------------
    # 5. Validate real HTTP responses backed by real PostgreSQL
    # ------------------------------------------------------------------
    database_response = requests.get(
        f"{BASE_URL}/health/database",
        timeout=10,
    )
    assert database_response.status_code == 200
    assert database_response.json() == {
        "status": "healthy",
        "database": "available",
    }

    summaries_response = requests.get(
        f"{BASE_URL}/daily-summaries",
        params={"limit": 1},
        timeout=10,
    )
    assert summaries_response.status_code == 200
    summaries_payload = summaries_response.json()
    assert len(summaries_payload) == 1
    assert summaries_payload[0]["date"] == generated_date.isoformat()
    assert summaries_payload[0]["total_transactions"] > 0
    assert len(summaries_payload[0]["coffee_sales"]) == 15

    prediction_response = requests.get(
        f"{BASE_URL}/predictions/latest",
        timeout=10,
    )
    assert prediction_response.status_code == 200
    prediction_payload = prediction_response.json()
    assert prediction_payload["as_of_date"] == generated_date.isoformat()
    for column in prediction_columns:
        assert prediction_payload[column] is not None

    transactions_response = requests.get(
        f"{BASE_URL}/transactions/recent",
        params={"limit": 10},
        timeout=10,
    )
    assert transactions_response.status_code == 200
    assert 0 < len(transactions_response.json()) <= 10

    status_response = requests.get(
        f"{BASE_URL}/simulation/status",
        timeout=10,
    )
    assert status_response.status_code == 200
    status_payload = status_response.json()
    assert status_payload["status"] == "running"
    assert status_payload["current_datetime"] == expected_next_start.isoformat()
    assert status_payload["tick_seconds"] == 0.5
    assert status_payload["virtual_minutes_per_tick"] == 15

    # The next day is selected, but its first tick has not run yet.
    metrics_response = requests.get(
        f"{BASE_URL}/metrics/live",
        timeout=10,
    )
    assert metrics_response.status_code == 200
    metrics_payload = metrics_response.json()
    assert metrics_payload["date"] == expected_next_start.date().isoformat()
    assert metrics_payload["total_transactions"] == 0
    assert metrics_payload["total_customers"] == 0
    assert metrics_payload["total_items_sold"] == 0

    print("Real PostgreSQL and Uvicorn API integration passed.")

finally:
    # Cleanup runs even when an assertion fails.
    stop_server(server_process)

    if engine is not None:
        engine.dispose()

    # Keep the dedicated database for future runs, but remove its app tables.
    if schema_created:
        run_alembic("downgrade", "base")


print("PostgreSQL full-stack integration test passed.")
