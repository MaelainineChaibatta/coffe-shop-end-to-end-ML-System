"""Black-box test for simulation-control endpoints using PostgreSQL."""

import os
import subprocess
import sys
import time
from pathlib import Path

import requests

from coffee_shop.api_dependencies import get_repository


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8011"

repository = get_repository()
original_state = repository.get_simulation_state()
if original_state is None:
    raise RuntimeError("Run scripts/init_database.py before this test")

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
        "8011",
    ],
    cwd=PROJECT_ROOT,
    env=environment,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

try:
    for _ in range(40):
        try:
            response = requests.get(f"{BASE_URL}/health", timeout=1)
            if response.status_code == 200:
                break
        except requests.ConnectionError:
            time.sleep(0.25)
    else:
        raise RuntimeError("The API did not start within 10 seconds")

    status_response = requests.get(
        f"{BASE_URL}/simulation/status",
        timeout=10,
    )
    assert status_response.status_code == 200
    assert status_response.json()["id"] == 1

    start_response = requests.post(
        f"{BASE_URL}/simulation/start",
        timeout=10,
    )
    assert start_response.status_code == 200
    assert start_response.json()["status"] == "running"
    assert start_response.json()["last_error"] is None

    # Starting twice is intentionally idempotent.
    repeated_start = requests.post(
        f"{BASE_URL}/simulation/start",
        timeout=10,
    )
    assert repeated_start.status_code == 200
    assert repeated_start.json()["status"] == "running"

    speed_response = requests.patch(
        f"{BASE_URL}/simulation/speed",
        json={
            "tick_seconds": 1.5,
            "virtual_minutes_per_tick": 10,
        },
        timeout=10,
    )
    assert speed_response.status_code == 200
    assert speed_response.json()["tick_seconds"] == 1.5
    assert speed_response.json()["virtual_minutes_per_tick"] == 10

    empty_speed = requests.patch(
        f"{BASE_URL}/simulation/speed",
        json={},
        timeout=10,
    )
    assert empty_speed.status_code == 422

    invalid_speed = requests.patch(
        f"{BASE_URL}/simulation/speed",
        json={"tick_seconds": 0},
        timeout=10,
    )
    assert invalid_speed.status_code == 422

    pause_response = requests.post(
        f"{BASE_URL}/simulation/pause",
        timeout=10,
    )
    assert pause_response.status_code == 200
    assert pause_response.json()["status"] == "paused"

    final_status = requests.get(
        f"{BASE_URL}/simulation/status",
        timeout=10,
    )
    assert final_status.status_code == 200
    assert final_status.json()["status"] == "paused"

    # API controls state only; it never advances the virtual clock itself.
    assert (
        final_status.json()["current_datetime"]
        == original_state["current_datetime"].isoformat()
    )

    print("Simulation-control API test passed.")
finally:
    server.terminate()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=5)

    # Leave the development database exactly as it was before the test.
    repository.update_simulation_state(
        status=original_state["status"],
        current_datetime=original_state["current_datetime"],
        tick_seconds=original_state["tick_seconds"],
        virtual_minutes_per_tick=(
            original_state["virtual_minutes_per_tick"]
        ),
        opening_hour=original_state["opening_hour"],
        closing_hour=original_state["closing_hour"],
        last_error=original_state["last_error"],
    )

