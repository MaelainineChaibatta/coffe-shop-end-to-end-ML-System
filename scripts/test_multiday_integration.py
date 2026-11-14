"""
Prepare an isolated environment for the multi-day integration test.

This first part does not run the simulation yet. It creates a temporary
database, inserts historical data and prepares all required services.

"""
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
import numpy as np 
from pathlib import Path
import pandas as pd
from coffee_shop.database import (
    Base,
    create_database_engine,
    create_session_factory,
)
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator
from coffee_shop.generator_worker import PeriodicGeneratorWorker
from coffee_shop.repository import CoffeeShopRepository
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator
from datetime import datetime ,time ,timedelta
from fastapi.testclient import TestClient 
from coffee_shop.api import app 
from coffee_shop.api_dependencies import get_repository 



# __file__ is the current test script.
# parents[1] moves from scripts/ to the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

raw_df = pd.read_csv(
    PROJECT_ROOT
    / "data"
    / "raw"
    / "coffee_shop_transactions.csv",
    parse_dates=["date"],
)

# Daily aggregated historical data.
# Each row represents one completed day.
daily_df = pd.read_csv(
    PROJECT_ROOT
    / "data"
    / "processed"
    / "coffee_shop_daily_clean.csv",
    parse_dates=["date"],
)

# ------------------------------------------------------------------
# 2. Create an isolated test database
# ------------------------------------------------------------------
# ":memory:" means SQLite creates the database inside memory.
# It disappears automatically after this script finishes.
# StaticPool forces every session and TestClient thread to reuse the
# same in-memory SQLite connection and therefore the same test data.
engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={
        "check_same_thread": False,
    },
    poolclass=StaticPool,
)

# Read the SQLAlchemy table classes and create their tables
# inside the temporary database.
Base.metadata.create_all(engine)

# ------------------------------------------------------------------
# 3. Create the repository
# ------------------------------------------------------------------
# The session factory creates database sessions when the repository
# needs to read or write data.
session_factory = create_session_factory(engine)

# The repository provides clear methods for database operations.
repository = CoffeeShopRepository(session_factory)

# ------------------------------------------------------------------
# 4. Insert enough historical data for feature engineering
# ------------------------------------------------------------------
# Sort by date to make sure the data is chronological.
daily_df = (
    daily_df
    .sort_values("date")
    .reset_index(drop=True)
)

# The models contain 30-day rolling features.
# We use 40 days so every required feature can be calculated.
historical_seed = daily_df.tail(40).copy()

# Insert these historical days into the temporary database.
inserted_days = repository.seed_daily_history(historical_seed)

# ------------------------------------------------------------------
# 5. Prepare the simulation components
# ------------------------------------------------------------------
# The generator creates realistic synthetic transactions.
# A fixed seed makes the generated data repeatable between test runs.

generator = SyntheticTransactionGenerator(
    raw_df,
    seed=42
)

# The orchestrator handles the end-of-day process:
# aggregation -> feature engineering -> prediction -> database storage.
orchestrator = DatabaseDayOrchestrator(repository)

# The worker advances virtual time and asks the generator to create
# transactions. It also calls the orchestrator when a day closes.
worker = PeriodicGeneratorWorker(
    repository,
    generator,
    orchestrator
)

# ------------------------------------------------------------------
# 6. Validate the initial integration-test state
# ------------------------------------------------------------------
# All 40 selected historical days should have been inserted.
assert inserted_days == 40

# Reading the history from the database should also return 40 days.
stored_history = repository.get_daily_history()
assert len(stored_history) == 40

# No synthetic transaction has been generated yet.
recent_transactions = repository.get_recent_transactions()

assert recent_transactions.empty

latest_prediction = repository.get_latest_prediction()
assert latest_prediction is None

# The worker has not been initialized yet, so no simulation state
# should exist in the database.
simulation_state = repository.get_simulation_state()
assert simulation_state is None

print("multi-day integration env prepared...")

# ------------------------------------------------------------------
# 7. Determine when the simulation should begin
# ------------------------------------------------------------------
# Find the final date stored in our 40-day historical dataset.
#
# pandas returns a Timestamp, so .date() converts it into a standard
# Python date object.
latest_historical_date = (
    historical_seed["date"]
    .max()
    .date()
)

# The first generated day must come immediately after the final
# historical day.
expected_first_date = (
    latest_historical_date
    + timedelta(days=1)
)

# The coffee shop should begin its simulated day at 07:00.
#
# datetime.combine() combines:
# - the expected starting date
# - the opening time
expected_start_datetime = datetime.combine(
    expected_first_date,
    time(hour=7)
)

# ------------------------------------------------------------------
# 8. Initialize the simulation state
# ------------------------------------------------------------------
# Initialize the worker with Turbo simulation settings:
#
# Every 0.5 real seconds, the worker will advance the virtual
# coffee shop by 15 minutes.
#
# We only initialize the state here. We are not generating
# transactions yet.
initialized_state = worker.initialize_state(
    tick_seconds=0.5,
    virtual_minutes_per_tick=15,
    opening_hour=7,
    closing_hour=19
)

# ------------------------------------------------------------------
# 9. Validate the initialized state
# ------------------------------------------------------------------
# A newly initialized worker starts paused.
assert initialized_state["status"] == "paused"

# The virtual clock should point to 07:00 on the first generated day.
assert (
    initialized_state["current_datetime"] 
    == expected_start_datetime
)

# Confirm that the Turbo timing configuration was stored correctly.
assert initialized_state["tick_seconds"] == 0.5
assert initialized_state["virtual_minutes_per_tick"] == 15

# Confirm the simulated coffee-shop business hours.
assert initialized_state["opening_hour"] == 7
assert initialized_state["closing_hour"] == 19 

# The worker should not contain an error when it is initialized.
assert initialized_state["last_error"] is None 

# ------------------------------------------------------------------
# 10. Start the worker
# ------------------------------------------------------------------

# start() changes the simulation status from paused to running.
#
# It does not generate a transaction by itself. Transactions are
# generated later when run_tick() is called.
started_state = worker.start() 

# ------------------------------------------------------------------
# 11. Validate the running state
# ------------------------------------------------------------------
# The worker should now be ready to process simulation ticks.
assert started_state["status"] == "running"
assert (
    started_state["current_datetime"]
    == expected_start_datetime
)

# The Turbo configuration should remain unchanged after starting.
assert started_state["tick_seconds"] == 0.5
assert started_state["virtual_minutes_per_tick"] == 15

# No tick has run yet, so no transaction should exist.
recent_transactions = repository.get_recent_transactions()
assert recent_transactions.empty 

# No simulated day has closed yet, so no prediction should exist.
latest_prediction = repository.get_latest_prediction()
assert latest_prediction is None 

print("worker initialized and started corrctly...")

# ------------------------------------------------------------------
# 12. Run the first simulation tick
# ------------------------------------------------------------------
first_tick_result = worker.run_tick()

expected_tick_end = (
    expected_start_datetime
    +timedelta(minutes=15)
)

assert first_tick_result["status"] == "running"
assert (
    first_tick_result["processed_from"]
    == expected_start_datetime
)
assert (
    first_tick_result["processed_to"]
    == expected_tick_end
)
assert (
    first_tick_result["current_datetime"]
    == expected_tick_end
)
assert first_tick_result["transactions_inserted"] >= 0
assert first_tick_result["day_closed"] is False 
assert first_tick_result["close_result"] is None 

# ------------------------------------------------------------------
# 14. Read the generated transactions from the database
# ------------------------------------------------------------------
# Read every transaction currently stored for the first simulated date.
first_tick_transactions = (
    repository.get_transactions_for_date(
        expected_first_date
    )
)
# The number stored in the database must match the number reported by
# the worker.
assert len(first_tick_transactions) == (
    first_tick_result["transactions_inserted"]
)

# ------------------------------------------------------------------
# 15. Validate the transaction data
# ------------------------------------------------------------------
# Convert the database date column to standard Python date values.
stored_dates = (
    pd.to_datetime(first_tick_transactions["date"])
    .dt.date
)

# Every transaction generated during this tick must belong to the
# expected simulated day.
assert (
    stored_dates
    == expected_first_date
).all()

# Each transaction must have a unique transaction ID.
#
# is_unique is a property, so it does not use parentheses.
assert first_tick_transactions["transaction_id"].is_unique

# Expected revenue:
# quantity purchased × final price of one item
expected_revenue = (
    first_tick_transactions["quantity"]
    * first_tick_transactions["final_unit_price"]
)
assert np.allclose(
    first_tick_transactions["order_revenue"],
    expected_revenue,
)

# Expected ingredient cost:
# quantity purchased × ingredient cost of one item
expected_cost = (
    first_tick_transactions["quantity"]
    * first_tick_transactions["ingredient_cost"]
)
assert np.allclose(
    first_tick_transactions["order_cost"],
    expected_cost,
)

# Expected profit:
# order revenue − total ingredient cost
expected_profit = (
    first_tick_transactions["order_revenue"]
    - first_tick_transactions["order_cost"]
)
assert np.allclose(
    first_tick_transactions["profit"],
    expected_profit,
)

# ------------------------------------------------------------------
# 17. Confirm that the simulated day is still open
# ------------------------------------------------------------------

# The database began with 40 completed historical days.
#
# The current simulated day is not finished, so the history should
# still contain exactly 40 rows.
assert len(repository.get_daily_history()) == 40

# Predictions are created only after a complete day closes.
assert repository.get_latest_prediction() is None 

# ------------------------------------------------------------------
# 18. Confirm that the virtual clock was persisted
# ------------------------------------------------------------------

# Read the simulation state back from the database instead of trusting
# only the value returned by run_tick().
state_after_first_tick = repository.get_simulation_state()

# The state must exist because the worker was initialized earlier.
assert state_after_first_tick is not None 

# The time saved in the database should now be 07:15.
assert state_after_first_tick["current_datetime"] == expected_tick_end

# The state should remain running.
assert state_after_first_tick["status"] == "running"

print("first 15min simulation tick passed...")

# ------------------------------------------------------------------
# 19. Continue running ticks until the first day closes
# ------------------------------------------------------------------

# The first 15-minute tick was already processed earlier.
# Start the daily transaction counter with the number of transactions
# inserted during that first tick.

total_inserted_transactions = first_tick_result["transactions_inserted"]
# This variable will hold the result of the tick that closes the day.
# It starts as None because the day has not closed yet.
closing_tick_result = None 

# Run at most 60 additional ticks.
# The simulation advances by 15 virtual minutes per tick.
# The current time is 07:15 and the day closes at 20:00, so 60 ticks
# are more than enough.
#
for tick_number in range(60):
    tick_result = worker.run_tick()
    # Add the number of transactions generated during this tick to
    # the complete-day transaction counter.
    total_inserted_transactions += tick_result["transactions_inserted"]
    # The final tick of the day returns day_closed=True.
    if tick_result["day_closed"] is True:
        closing_tick_result = tick_result
        break

# ------------------------------------------------------------------
# 20. Confirm that the day successfully closed
# ------------------------------------------------------------------
assert closing_tick_result is not None
assert closing_tick_result["day_closed"] is True 
# close_result contains the output from DatabaseDayOrchestrator:
# - closed_date
# - daily_summary
# - predictions
close_result = closing_tick_result["close_result"]
assert close_result is not None
# The closed date is returned as an ISO string, for example:
# "2026-08-19".
assert close_result["closed_date"] == expected_first_date.isoformat()
# ------------------------------------------------------------------
# 21. Validate the final simulated interval
# ------------------------------------------------------------------
# The configured closing_hour is 19.
# This means the coffee shop accepts transactions during hour 19 and
# reaches its closing boundary at 20:00.
expected_closing_time = datetime.combine(
    expected_first_date,
    time(hour=20)
)
# The final tick should finish exactly at the closing boundary.
assert (
    closing_tick_result["processed_to"]
    == expected_closing_time
)
# ------------------------------------------------------------------
# 22. Validate all transactions from the completed day
# ------------------------------------------------------------------
# Read all transactions stored for the simulated date.
complete_day_transactions = (
    repository.get_transactions_for_date(
        expected_first_date
    )
)
# A completed coffee-shop day must contain transactions.
assert total_inserted_transactions > 0
# The number of database rows must equal the total number reported by
# every worker tick, including the first 07:00–07:15 tick.
assert len(complete_day_transactions) == total_inserted_transactions
# Every transaction ID for the completed day should remain unique.
assert complete_day_transactions["transaction_id"].is_unique
# ------------------------------------------------------------------
# 23. Validate the new daily summary
# ------------------------------------------------------------------
# Before generating this day, the database contained 40 historical
# summaries.
# Closing the generated day should add exactly one new summary.
history_after_close = repository.get_daily_history()
assert len(history_after_close) == 41
# The newly inserted summary should be the final chronological row.
latest_summary = history_after_close.iloc[-1]
assert(
    pd.to_datetime(latest_summary["date"]).date()
    == expected_first_date
)
# Confirm that this date exists exactly once in the daily history.
#
# This protects the system from accidentally inserting the same
# completed day more than once.
history_dates=(
    pd.to_datetime(history_after_close["date"])
    .dt.date
)
assert(
    history_dates
    == expected_first_date
).sum() == 1
# A completed business day should contain positive business totals.
assert latest_summary["total_transactions"] > 0
assert latest_summary["total_customers"] > 0
assert latest_summary["total_items_sold"] > 0
assert latest_summary["total_revenue"] > 0
assert latest_summary["total_profit"] > 0
# The summary returned directly by the orchestrator should also belong
# to the expected completed date.
assert close_result["daily_summary"]["date"] == expected_first_date.isoformat()
# ------------------------------------------------------------------
# 24. Validate the saved ML prediction
# ------------------------------------------------------------------
# The end-of-day orchestrator should have:
#
# 1. Built the daily summary.
# 2. Generated model features.
# 3. Loaded the three production models.
# 4. Generated predictions.
# 5. Stored the predictions in the database.
latest_prediction = repository.get_latest_prediction()
assert latest_prediction is not None
# The prediction must belong to the day that just closed.
assert latest_prediction["as_of_date"] == expected_first_date
# These are the three prediction outputs required by the project.
prediction_columns = [
    "customers_next_day",
    "profit_next_7_days",
    "most_popular_coffee_next_7_days",
]
# Confirm that every prediction exists and is not missing.
for prediction_column in prediction_columns:
    assert prediction_column in latest_prediction
    assert latest_prediction[prediction_column] is not None

# The predictions returned by close_day() should match the predictions
# persisted in the database.
for prediction_column in prediction_columns:
    assert (
        close_result["predictions"][prediction_column]
        == latest_prediction[prediction_column]
    )
# ------------------------------------------------------------------
# 25. Validate the transition to the next virtual day
# ------------------------------------------------------------------

# After closing the first generated day, the worker should automatically
# move to the following calendar day.
expected_next_date = (
    expected_first_date
    + timedelta(days=1)
)
# Every new simulated business day begins at the configured opening
# hour, which is 07:00.
expected_next_start = datetime.combine(
    expected_next_date,
    time(hour=7)
)
# Read the new state from the database.
state_after_close = repository.get_simulation_state()
assert state_after_close is not None
# The virtual clock should now point to the next day at 07:00.
assert(
    state_after_close["current_datetime"]
    == expected_next_start
)
# The worker remains running so it can immediately process the next
# simulated day.
assert state_after_close["status"] == "running"
# Turbo configuration should remain unchanged.
assert state_after_close["tick_seconds"] == 0.5
assert state_after_close["virtual_minutes_per_tick"] == 15

# ------------------------------------------------------------------
# 26. Confirm that the next day has not generated data yet
# ------------------------------------------------------------------
# The virtual clock has moved to the next date, but no tick has been
# processed for that day yet.
next_day_transactions = (
    repository.get_transactions_for_date(
        expected_next_date
    )
)
assert next_day_transactions.empty
print("first complete simulated day passed...")

# Keep a record of every generated date.
generated_dates = [expected_first_date]
# Day offsets 1 and 2 represent the next two days.
for day_offset in range(1 ,3):
    expected_day = (
        expected_first_date
        +timedelta(days=day_offset)
    )
    day_transaction_count = 0
    day_closing_result = None
    for tick_number in range(60):
        tick_result = worker.run_tick()
        day_transaction_count += tick_result[
            "transactions_inserted"
        ]
        if tick_result["day_closed"] is True:
            day_closing_result  = tick_result
            break

    assert day_closing_result  is not None
    assert day_closing_result ["day_closed"] is True 
    close_result = day_closing_result ["close_result"]
    assert close_result["closed_date"] == expected_day.isoformat()
    assert day_transaction_count > 0
    # --------------------------------------------------------------
    # Validate transactions stored for the current day
    # --------------------------------------------------------------
    day_transactions = (
        repository.get_transactions_for_date(
            expected_day
        )
    )
    # The database row count must match the total number reported by
    # all worker ticks for this day.
    assert len(day_transactions) == day_transaction_count
    # The completed day must not have an empty transaction table.
    assert not day_transactions.empty
    # Transaction identifiers must remain unique within this day.
    assert day_transactions["transaction_id"].is_unique
    # Convert the transaction dates to standard Python date objects.
    transaction_dates = (
        pd.to_datetime(day_transactions["date"])
        .dt.date
    )
    # Every transaction should belong to the current expected date.
    assert (transaction_dates == expected_day).all()
    # --------------------------------------------------------------
    # Validate the growing daily history
    # --------------------------------------------------------------
    history = repository.get_daily_history()
    # History sizes should be:
    #
    # First generated day:  40 + 1 = 41
    # Second generated day: 40 + 2 = 42
    # Third generated day:  40 + 3 = 43
    #
    # Since day_offset is 1 for the second day and 2 for the third,
    # adding one converts the offset into the number of generated days.
    expected_history_length = (
        40
        +day_offset
        +1
    )
    assert len(history) == expected_history_length
    # The newest history row should represent the day that just closed.
    latest_summary = history.iloc[-1]
    assert (
        pd.to_datetime(latest_summary["date"]).date()
        == expected_day
    )
    # Confirm that the important daily business totals are positive.
    assert latest_summary["total_transactions"] > 0
    assert latest_summary["total_customers"] > 0
    assert latest_summary["total_items_sold"] > 0
    assert latest_summary["total_revenue"] > 0
    assert latest_summary["total_profit"] > 0

    # --------------------------------------------------------------
    # Validate the newest model prediction
    # --------------------------------------------------------------
    latest_prediction = repository.get_latest_prediction()
    assert latest_prediction is not None
    # The newest prediction must belong to the day that just closed.
    assert latest_prediction["as_of_date"] == expected_day
    # Confirm that all three model outputs exist and contain values.
    for prediction_column in prediction_columns:
        assert prediction_column in latest_prediction
        assert (
            latest_prediction[prediction_column]
            is not None
        )
    # Confirm that the predictions returned by the orchestrator are
    # the same predictions persisted in the database.
    for prediction_column in prediction_columns:
        assert (
            close_result["predictions"][prediction_column]
            == latest_prediction[prediction_column]
        )
    # --------------------------------------------------------------
    # Validate the transition to the following day
    # --------------------------------------------------------------
    # Every new simulated day should begin at 07:00.
    expected_following_date = (
        expected_day
        + timedelta(days=1)
    )
    expected_following_start = datetime.combine(
        expected_following_date,
        time(hour=7),
    )
    current_state = repository.get_simulation_state()
    assert current_state is not None
    # After closing a day, the worker should automatically move to the
    # next date at the opening hour.
    assert current_state["current_datetime"] == expected_following_start
    # The worker remains active between simulated days.
    assert current_state["status"] == "running"
    # Turbo timing should remain unchanged.
    assert current_state["tick_seconds"] == 0.5 
    assert current_state["virtual_minutes_per_tick"] == 15 
    # No transaction should exist for the following day yet because
    # its first tick has not been processed.
    following_day_transactions = (
        repository.get_transactions_for_date(expected_following_date)
    )
    assert following_day_transactions.empty
    # Store this completed date for the final multi-day checks.
    generated_dates.append(expected_day)
# ------------------------------------------------------------------
# 28. Validate the complete three-day result
# ------------------------------------------------------------------

# The database should now contain:
#
# 40 historical days + 3 generated days = 43 daily summaries.
final_history = repository.get_daily_history()
assert len(final_history) == 43
# We should have recorded exactly three generated dates.
assert len(generated_dates) == 3
# Converting the list to a set removes duplicates.
# If the set still contains three dates, all generated dates are unique.
assert len(set(generated_dates)) == 3
# The dates should already appear from earliest to latest.
assert generated_dates == sorted(generated_dates)
# ------------------------------------------------------------------
# 29. Confirm that every generated date has transactions
# ------------------------------------------------------------------
for generated_date in generated_dates:
    generated_day_transactions = (
        repository.get_transactions_for_date(generated_date)
    )
    assert not generated_day_transactions.empty
    # Every generated day should maintain unique transaction IDs.
    assert generated_day_transactions["transaction_id"].is_unique
# ------------------------------------------------------------------
# 30. Validate the final prediction
# ------------------------------------------------------------------
final_prediction = repository.get_latest_prediction()
assert final_prediction is not None
# The third generated day is two days after the first generated day.
expected_third_day = (
    expected_first_date
    +timedelta(days=2)
)
assert final_prediction["as_of_date"] == expected_third_day
# Confirm that the final prediction still contains every model output.
for prediction_column in prediction_columns:
    assert prediction_column in final_prediction
    assert final_prediction[prediction_column] is not None
# ------------------------------------------------------------------
# 31. Validate the worker's final position
# ------------------------------------------------------------------
# After completing three generated days, the worker should be ready
# to begin the fourth generated day.
expected_fourth_day_start = datetime.combine(
    expected_first_date + timedelta(days=3),
    time(hour=7)
)
final_state = repository.get_simulation_state()
assert final_state is not None
# The virtual clock should be positioned on day four at 07:00.
assert final_state["current_datetime"] == expected_fourth_day_start
assert final_state["status"] == "running" 
# The automatic Turbo configuration should still be active.
assert final_state["tick_seconds"] == 0.5
assert final_state["virtual_minutes_per_tick"] == 15

print("three consecutive simulated days passed...")
# ------------------------------------------------------------------
# 32. Connect FastAPI to the integration-test repository
# ------------------------------------------------------------------

# Normally, FastAPI calls get_repository(), which returns a repository
# connected to the real PostgreSQL database.
#
# During this test, we want the API to use our temporary SQLite
# repository containing the three generated days.
#
# FastAPI dependency_overrides allows us to replace the normal
# repository dependency temporarily.
app.dependency_overrides[get_repository] = (
    lambda:repository
)
try:
    # TestClient allows us to call FastAPI endpoints without starting
    # a real Uvicorn web server.
    #
    # Requests still pass through:
    # - FastAPI routing
    # - dependency injection
    # - endpoint functions
    # - Pydantic response validation
    # - JSON serialization
    with TestClient(app) as client:
        # ----------------------------------------------------------
        # 33. Test the basic API health endpoint
        # ----------------------------------------------------------
        health_response = client.get("/health")
        # HTTP 200 means the API is running correctly.
        assert health_response.status_code == 200 
        # ----------------------------------------------------------
        # 34. Test database connectivity through the API
        # ----------------------------------------------------------
        database_response = client.get("/health/database")
        assert database_response.status_code == 200 
        # Convert the JSON HTTP response into a Python dictionary.
        database_payload = database_response.json()
        assert database_payload["status"] == "healthy"
        assert database_payload["database"] == "available"
         # ----------------------------------------------------------
        # 35. Test the daily-summary endpoint
        # ----------------------------------------------------------
        # Request only the three newest completed days.
        summaries_response = client.get(
            "/daily-summaries",
            params={"limit":3}
        )
        assert summaries_response.status_code == 200
        summaries_payload = summaries_response.json()
        # The API should return exactly three summaries.
        assert len(summaries_payload) == 3
        # API dates are serialized into ISO strings such as:
        #
        # "2026-08-19"
        expected_generated_date_strings = [
            generated_date.isoformat()
            for generated_date in generated_dates
        ]
        returned_summary_dates = [
            summary["date"]
            for summary in summaries_payload
        ]
        # The three API dates should match the three dates generated by
        # the simulation, in chronological order.
        assert returned_summary_dates == expected_generated_date_strings
        # Confirm that every returned summary includes useful business
        # values and the 15 coffee-sales totals.
        for summary in summaries_payload:
            assert summary["total_transactions"] > 0
            assert summary["total_customers"] > 0
            assert summary["total_revenue"] > 0
            assert summary["total_profit"] > 0
            assert "coffee_sales" in summary
            assert len(summary["coffee_sales"]) == 15
        # ----------------------------------------------------------
        # 36. Test the latest-prediction endpoint
        # ----------------------------------------------------------
        prediction_response = client.get("/predictions/latest")
        assert prediction_response.status_code == 200
        prediction_payload = prediction_response.json()
        # The newest prediction should belong to the third generated
        # day.
        assert prediction_payload["as_of_date"] == expected_third_day.isoformat()                
        # Confirm that the API returns all three model outputs.
        for prediction_column in prediction_payload:
            assert prediction_column in prediction_payload
            assert prediction_payload[prediction_column] is not None
        # ----------------------------------------------------------
        # 37. Test the recent-transactions endpoint
        # ----------------------------------------------------------
        # Ask the API for no more than ten recent transactions.
        transactions_response = client.get(
            "/transactions/recent",
            params={"limit":10}
        )
        assert transactions_response.status_code == 200 
        transactions_payload = transactions_response.json()
        # The database contains generated transactions, so the response
        # must not be empty.
        assert len(transactions_payload) > 0
        # The endpoint must respect the requested maximum limit.
        assert len(transactions_payload) <= 10
        # Confirm that important transaction fields are serialized.
        required_transaction_fields = [
            "transaction_id",
            "customer_id",
            "date",
            "coffee_type",
            "quantity",
            "order_revenue",
            "order_cost",
            "profit",
        ]
        for transaction in transactions_payload:
            for required_field in required_transaction_fields:
                assert required_field in transaction
        # ----------------------------------------------------------
        # 38. Test the simulation-status endpoint
        # ----------------------------------------------------------
        status_response = client.get("/simulation/status") 
        assert status_response.status_code == 200
        status_payload = status_response.json()
        # The worker should still be running after completing three
        # generated days.
        assert status_payload["status"] == "running"
        # FastAPI serializes datetime values into ISO strings such as:
        #
        # "2026-08-22T07:00:00"
        assert status_payload["current_datetime"] == expected_fourth_day_start.isoformat()
        # Confirm that Turbo configuration remains active.
        assert status_payload["tick_seconds"] == 0.5
        assert status_payload["virtual_minutes_per_tick"] == 15 
        assert status_payload["opening_hour"] == 7
        assert status_payload["closing_hour"] == 19
        assert status_payload["last_error"] is None
        # ----------------------------------------------------------
        # 39. Test the live-metrics endpoint
        # ----------------------------------------------------------
        metrics_response = client.get("/metrics/live")
        assert metrics_response.status_code == 200 
        metrics_payload = metrics_response.json()
        # The worker has moved to the fourth generated day.
        assert metrics_payload["date"] == (
            expected_fourth_day_start
            .date()
            .isoformat()
        )
        assert metrics_payload["simulation_status"] == "running"
        # No tick has been processed for day four yet.
        #
        # Therefore, all live business totals should currently be zero.
        assert metrics_payload["total_transactions"] == 0
        assert metrics_payload["total_customers"] == 0
        assert metrics_payload["total_items_sold"] == 0
        assert metrics_payload["total_revenue"] == 0
        assert metrics_payload["total_cost"] == 0
        assert metrics_payload["total_profit"] == 0
        assert metrics_payload["top_coffee"] is None
        assert metrics_payload["coffee_sales"] == {}
    # ------------------------------------------------------------------
    # 40. Remove the temporary FastAPI dependency override
    # ------------------------------------------------------------------
finally:
    # This cleanup always runs, including when an assertion fails.
    #
    # Removing the override prevents this temporary repository from
    # affecting another API test in the same Python process.
    app.dependency_overrides.pop(
        get_repository,
        None
    )

print("database-backed api integration passed...")















