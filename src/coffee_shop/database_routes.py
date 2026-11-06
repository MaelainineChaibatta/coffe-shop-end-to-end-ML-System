"""Read-only FastAPI endpoints backed by PostgreSQL."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError

from .api_dependencies import get_repository
from .constants import COFFEE_COLUMNS
from .repository import CoffeeShopRepository
from .schemas import (
    DailySummaryResponse,
    DatabaseHealthResponse,
    LiveMetricsResponse,
    PredictionSnapshotResponse,
    TransactionResponse,
)


router = APIRouter(tags=["database"])


@router.get(
    "/health/database",
    response_model=DatabaseHealthResponse,
    summary="Check database connectivity",
)
def database_health(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> DatabaseHealthResponse:
    try:
        repository.ping()
        return DatabaseHealthResponse(
            status="healthy",
            database="available",
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from error


@router.get(
    "/transactions/recent",
    response_model=list[TransactionResponse],
    summary="Read the latest generated transactions",
)
def recent_transactions(
    limit: int = Query(default=50, ge=1, le=500),
    repository: CoffeeShopRepository = Depends(get_repository),
) -> list[dict]:
    try:
        return repository.get_recent_transactions(limit).to_dict(orient="records")
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read transactions",
        ) from error


@router.get(
    "/metrics/live",
    response_model=LiveMetricsResponse,
    summary="Read current simulated-day business metrics",
)
def live_metrics(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    try:
        return repository.get_live_metrics()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not calculate live metrics",
        ) from error


@router.get(
    "/daily-summaries",
    response_model=list[DailySummaryResponse],
    summary="Read completed daily summaries",
)
def daily_summaries(
    limit: int = Query(default=30, ge=1, le=3650),
    repository: CoffeeShopRepository = Depends(get_repository),
) -> list[dict]:
    try:
        history = repository.get_daily_history(limit=limit)
        response: list[dict] = []
        for record in history.to_dict(orient="records"):
            coffee_sales = {
                coffee: int(record.pop(coffee))
                for coffee in COFFEE_COLUMNS
            }
            record["coffee_sales"] = coffee_sales
            response.append(record)
        return response
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read daily summaries",
        ) from error


@router.get(
    "/predictions/latest",
    response_model=PredictionSnapshotResponse,
    summary="Read the newest persisted model predictions",
)
def latest_prediction(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    try:
        prediction = repository.get_latest_prediction()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read predictions",
        ) from error

    if prediction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No predictions are available yet",
        )
    return prediction
