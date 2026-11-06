"""Black-box test for the PostgreSQL-backed FastAPI endpoints."""

import os
import subprocess
import sys
import time
from pathlib import Path

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8010"


environment = os.environ.copy()
environment["PYTHONPATH"] = str(PROJECT_ROOT / "src")

server = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "uvicorn",
        "coffee_shop.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8010",
    ],
    cwd=PROJECT_ROOT,
    env=environment,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

try:
    # Wait briefly for Uvicorn to finish startup.
    for _ in range(40):
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=1)
            if response.status_code == 200:
                break
        except requests.ConnectionError:
            time.sleep(0.25)
    else:
        raise RuntimeError("The API did not start within 10 seconds")

    database_health = requests.get(
        f"{BASE_URL}/health/database",
        timeout=10,
    )
    assert database_health.status_code == 200
    assert database_health.json() == {
        "status": "healthy",
        "database": "available",
    }

    recent = requests.get(
        f"{BASE_URL}/transactions/recent",
        params={"limit": 5},
        timeout=10,
    )
    assert recent.status_code == 200
    assert isinstance(recent.json(), list)
    assert len(recent.json()) <= 5

    live = requests.get(f"{BASE_URL}/metrics/live", timeout=10)
    assert live.status_code == 200
    live_payload = live.json()
    assert live_payload["date"] == "2026-08-19"
    assert live_payload["simulation_status"] == "paused"
    assert live_payload["total_transactions"] == 0
    assert live_payload["coffee_sales"] == {}

    summaries = requests.get(
        f"{BASE_URL}/daily-summaries",
        params={"limit": 3},
        timeout=10,
    )
    assert summaries.status_code == 200
    assert len(summaries.json()) == 3
    assert len(summaries.json()[-1]["coffee_sales"]) == 15

    # Before the first generated day closes, no database prediction exists.
    prediction = requests.get(
        f"{BASE_URL}/predictions/latest",
        timeout=10,
    )
    assert prediction.status_code in {200, 404}
    if prediction.status_code == 200:
        prediction_payload = prediction.json()
        assert "customers_next_day" in prediction_payload
        assert "profit_next_7_days" in prediction_payload
        assert "most_popular_coffee_next_7_days" in prediction_payload

    invalid_limit = requests.get(
        f"{BASE_URL}/transactions/recent",
        params={"limit": 0},
        timeout=10,
    )
    assert invalid_limit.status_code == 422

    print("Database-backed API test passed.")
finally:
    server.terminate()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=5)

