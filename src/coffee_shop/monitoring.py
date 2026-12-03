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































