from fastapi import (
    FastAPI,
    HTTPException,
    Request
)
from .prediction_service import predict_all
from .schemas import (
    PredictionRequest,
    PredictionResponse,
    DailyHistoryRequest
)
from .feature_service import build_latest_feature_row
from .database_routes import router as database_router
from .simulation_routes import router as simulation_router
import pandas as pd
from .monitoring import (
    build_metrics_response,
    record_http_request
)
from time import perf_counter



app =  FastAPI(
    title="Coffee shop prediction API",
    version="1.1.0"
)

@app.middleware("http")
async def collect_http_metrics(
    request:Request,
    call_next
):
    """
    Measure every HTTP request processed by FastAPI.

    The middleware starts a timer before FastAPI processes the
    request. After processing finishes, it records the response
    status and total duration.
    """
    start_time = perf_counter()

    # Assume an internal-server-error status initially.
    # If an unexpected exception occurs, the request is recorded
    # as a 500 response.
    status_code = 500

    try:
        # Pass the request to the correct FastAPI endpoint
        response = await call_next(request)
        # Save the real status returned by the endpoint.
        status_code = response.status_code

        return response
    
    finally:
        # `finally` runs for both successful and failed requests.
        duration_seconds = perf_counter()-start_time

        # After FastAPI performs routing, `scope["route"]` contains
        # the matched route object.
        route = request.scope.get("route")

        if route is not None:
            # This produces stable paths such as:
            # /transactions/{transaction_id}
            #
            # It avoids recording every real ID as a new metric label.
            path = route.path
        else:
            path = "unmatched"

        record_http_request(
            method=request.method,
            path=path,
            status_code=status_code,
            duration_seconds=duration_seconds
        )

app.include_router(database_router)
app.include_router(simulation_router)

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

@app.get(
    "/metrics",
    include_in_schema=False
)
def metrics():
    """
    Expose application metrics for Prometheus.

    Prometheus will periodically call this endpoint and collect
    the measurements returned by the Prometheus Python client.
    """
    return build_metrics_response()

@app.post(
    "/predict", 
    response_model = PredictionResponse # define the expected API response structure
)
def predict(request:PredictionRequest):
    try:
        feature_row = pd.DataFrame(
            [request.features] # convert to one row dataframe
        )

        predictions = predict_all(
            feature_row
        )

        return PredictionResponse( # validate the response structure defined before
            **predictions # unpack prediction dict to validate types
        )
    
    except (TypeError,ValueError) as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error        

@app.post(
    "/predict/from-history",
    response_model=PredictionResponse
)
def predict_from_history(request:DailyHistoryRequest):
    try:
        history_df = pd.DataFrame(
            request.daily_history
        )
        feature_row = build_latest_feature_row(history_df)
        predictions = predict_all(feature_row)

        return PredictionResponse(
            **predictions          
        )                # validate structure defined in schemas
    except (TypeError ,ValueError) as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error





















