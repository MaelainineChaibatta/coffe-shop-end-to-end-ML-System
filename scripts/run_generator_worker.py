"""Start the periodic synthetic-transaction worker."""

import argparse
import logging
from pathlib import Path

import pandas as pd
import os
from coffee_shop.database import create_database_engine, create_session_factory
from coffee_shop.database_orchestrator import DatabaseDayOrchestrator
from coffee_shop.generator_worker import PeriodicGeneratorWorker
from coffee_shop.repository import CoffeeShopRepository
from coffee_shop.synthetic_generator import SyntheticTransactionGenerator
from prometheus_client import start_http_server


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--start",
        action="store_true",
        help="Put a paused simulator into running state before the loop starts.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Read the worker metrics port from the environment.
    #
    # Docker and Prometheus will use port 8001 by default, but the
    # environment variable allows us to change it without editing code
    metrics_port = int(
        os.getenv(
            "WORKER_METRICS_PORT",
            "80001"
        )
    )
    # Start a small background HTTP server for Prometheus.
    #
    # This server is separate from FastAPI. Its only responsibility is
    # returning worker metrics from:
    #
    #     http://localhost:8001/metrics
    #
    # 0.0.0.0 means the server accepts connections from other Docker
    # containers, including the future Prometheus container.
    start_http_server(
        port=metrics_port,
        addr="0.0.0.0"
    )

    logging.info(
        "Worker pormetheus metrics available on port %s",
        metrics_port
    )
    
    engine = create_database_engine()
    repository = CoffeeShopRepository(create_session_factory(engine))
    raw_history = pd.read_csv(
        PROJECT_ROOT / "data" / "raw" / "coffee_shop_transactions.csv",
        parse_dates=["date"],
    )
    generator = SyntheticTransactionGenerator(raw_history)
    orchestrator = DatabaseDayOrchestrator(repository)
    worker = PeriodicGeneratorWorker(repository, generator, orchestrator)
    worker.initialize_state()

    if args.start:
        worker.start()

    worker.run_forever()


if __name__ == "__main__":
    main()

