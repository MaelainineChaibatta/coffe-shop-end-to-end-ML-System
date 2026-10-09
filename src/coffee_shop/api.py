

from fastapi import FastAPI ,HTTPException
from .prediction_service import predict_all
from .schemas import PredictionRequest ,PredictionResponse
import pandas as pd 

app =  FastAPI(
    title="Coffee shop prediction API",
    version="1.0.0"
)

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
    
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























