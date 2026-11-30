from fastapi import FastAPI, HTTPException
from .prediction_service import predict_all
from .schemas import PredictionRequest, PredictionResponse, DailyHistoryRequest
from .feature_service import build_latest_feature_row
from .database_routes import router as database_router
from .simulation_routes import router as simulation_router
import pandas as pd
from .monitoring import build_metrics_response

app =  FastAPI(
    title="Coffee shop prediction API",
    version="1.1.0"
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





















