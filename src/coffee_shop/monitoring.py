"""
Prometheus monitoring utilities for the coffee-shop application.

This module is responsible for generating metrics in the text format
understood by Prometheus.

"""
from fastapi import Response 
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    generate_latest ,
    Counter,
    Histogram,
    Gauge
)

# ------------------------------------------------------------------
# HTTP request counter
# ------------------------------------------------------------------
# A Counter can only increase.
#
# Labels let us separate requests by:
# - HTTP method: GET, POST, etc.
# - API route: /health, /predict, etc.
# - HTTP status: 200, 404, 422, 500, etc.
HTTP_REQUESTS_TOTAL = Counter(
    name="coffee_shop_http_requests_total",
    documentation="Total number of http requests received by the API",
    labelnames=[
        "method",
        "path",
        "status_code"
    ]
)
# ------------------------------------------------------------------
# HTTP request duration
# ------------------------------------------------------------------
# A Histogram records how long requests take.
#
# Prometheus will organize durations into buckets, allowing us to
# calculate average latency and percentiles such as p95 later.
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    name="coffee_shop_http_request_duration_seconds",
    documentation="Time spent processing the http requests in seconds",
    labelnames=[
        "method",
        "path",
    ]
)

# ------------------------------------------------------------------
# ML prediction counter
# ------------------------------------------------------------------
# This Counter records how many predictions each model performs.
#
# Labels:
# - model_name: customers, profit or coffee
# - status: success or error
MODEL_PREDICTION_TOTAL = Counter(
    name="coffee_shop_model_predictions_total",
    documentation=(
        "total number of predictions performed by each production model"
    ),
    labelnames=[
        "model_name",
        "status"
    ]
)

# ------------------------------------------------------------------
# ML inference-duration histogram
# ------------------------------------------------------------------
# This Histogram measures how many seconds each model needs
# to produce one prediction.
MODEL_PREDICTION_DURATION_SECONDS = Histogram(
    name="coffee_shop_model_prediction_duration_seconds",
    documentation=(
        "time spent generating predictions with each model"
    ),
    labelnames=[
        "model_name"
    ]
)

# ------------------------------------------------------------------
# Worker tick counter
# ------------------------------------------------------------------
# A tick is one execution cycle of the simulation worker.
#
# Possible statuses:
# - success: the worker successfully processed a running simulation.
# - skipped: the simulation was paused, so no data was generated.
# - error: the worker encountered an exception.

WORKER_TICKS_TOTAL = Counter(
    name="coffee_shop_worker_ticks_total",
    documentation="Total number of simulation worker ticks",
    labelnames=[
        "status"
    ]
)
# ------------------------------------------------------------------
# Worker tick duration
# ------------------------------------------------------------------
# Measures how long each worker cycle takes.
WORKER_TICKS_DURATION_SECONDS = Histogram(
    name="coffee_shop_worker_tick_duration_seconds",
    documentation="Time spent processing simulation worker ticks",
    labelnames=[
        "status"
    ]
)
# ------------------------------------------------------------------
# Generated transaction counter
# ------------------------------------------------------------------
# This increases by the number of transactions inserted during
# each successful simulation tick.
GENERATED_TRANSACTIONS_TOTAL = Counter(
    name="coffee_shop_generated_transactions_total",
    documentation="Total number of coffee-shop transactions generated"
)
# ------------------------------------------------------------------
# Completed simulated days
# ------------------------------------------------------------------
# This increases when a complete virtual business day closes.
SIMULATED_DAYS_COMPLETED_TOTAL  = Counter(
    name="coffee_shop_simulated_days_completed_total",
    documentation="Total number of completed simulated coffee-shop days"
)
# ------------------------------------------------------------------
# Latest successful worker activity
# ------------------------------------------------------------------
# This Gauge stores a Unix timestamp representing the time of the
# latest successful worker tick.
#
# Grafana can later alert us if this value becomes too old.
WORKER_LAST_SUCCESS_TIMESTAMP_SECONDS  = Gauge(
    name="coffee_shop_worker_latest_success_timestamp_seconds",
    documentation="Unix timestamp of the latest successful worker tick"
)

def record_http_request(
        *, # means reespect the order of params
        method:str,
        path:str,
        status_code:int,
        duration_seconds:float
)->None:
    """
    Record the result of one completed HTTP request.

    Parameters
    ----------
    method
        HTTP method such as GET or POST.

    path
        FastAPI route such as /health or /predict.

    status_code
        HTTP response status such as 200, 404 or 500.

    duration_seconds
        Total time required to process the request.
    """
    # increase the counter by one 
    HTTP_REQUESTS_TOTAL.labels(
        method=method,
        path=path,
        status_code=str(status_code)
    ).inc()

    # add the request duration to the histogram
    HTTP_REQUEST_DURATION_SECONDS.labels(
        method=method,
        path=path,
    ).observe(duration_seconds)

def record_model_prediction(
    *,
    model_name:str,
    status:str,
    duration_seconds:float
)->None:
    
    """
    Record the result and duration of one model prediction.

    Parameters
    ----------
    model_name
        Internal model name: customers, profit or coffee.

    status
        Prediction result: success or error.

    duration_seconds
        Number of seconds the model needed to generate its prediction.
    """
    # Increase the prediction counter for this model and status.
    MODEL_PREDICTION_TOTAL.labels(
        model_name=model_name,
        status=status
    ).inc()

    # Add the prediction duration to this model's histogram.
    MODEL_PREDICTION_DURATION_SECONDS.labels(
        model_name=model_name,
    ).observe(duration_seconds)

def record_worker_tick(
    *,
    status:str,
    duration_seconds:float,
    transactions_inserted:int=0,
    day_closed:bool=False
)->None:
    """
    Record the operational result of one worker tick.

    Parameters
    ----------
    status
        Result of the tick: success, skipped or error.

    duration_seconds
        Number of seconds required to process the tick.

    transactions_inserted
        Number of synthetic transactions saved during this tick.

    day_closed
        True when this tick completed an entire simulated day.
    """
    # Every attempted tick increments the counter.
    WORKER_TICKS_TOTAL.labels(
        status=status
    ).inc()

    # Record how long this tick required.
    WORKER_TICKS_DURATION_SECONDS.labels(
        status=status
    ).observe(duration_seconds)

    if status == "success":
        # Add the number of newly generated transactions.
        GENERATED_TRANSACTIONS_TOTAL.inc(
            transactions_inserted
        )
        # Save the current real-world Unix timestamp
        WORKER_LAST_SUCCESS_TIMESTAMP_SECONDS.set_to_current_time()

        if day_closed:
            SIMULATED_DAYS_COMPLETED_TOTAL.inc()

def build_metrics_response()-> Response:
    """
    Create an HTTP response containing the current Prometheus metrics.

    `generate_latest()` collects all metrics currently registered by
    the Python Prometheus client, including default Python process
    metrics such as memory usage, CPU time, and garbage collection.

    Returns
    -------
    Response
        A plain-text HTTP response formatted for Prometheus.
    """
    # generate_latest() creates a snapshot of the current metrics.
    metrics_data = generate_latest()
    
    # sends response to the client
    return Response(
        content=metrics_data,
        headers={
            "Content-Type":CONTENT_TYPE_LATEST,
        }
    )































