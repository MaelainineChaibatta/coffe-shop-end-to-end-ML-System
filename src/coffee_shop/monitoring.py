"""
Prometheus monitoring utilities for the coffee-shop application.

This module is responsible for generating metrics in the text format
understood by Prometheus.

"""
from fastapi import Response 
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    generate_latest 
)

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































