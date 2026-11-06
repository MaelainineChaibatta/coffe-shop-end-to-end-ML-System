"""FastAPI control plane for the periodic synthetic-data worker."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from .api_dependencies import get_repository
from .repository import CoffeeShopRepository
from .schemas import SimulationSpeedRequest, SimulationStateResponse


router = APIRouter(prefix="/simulation", tags=["simulation"])


def _require_state(repository: CoffeeShopRepository) -> dict:
    """Return initialized state or a clear API error."""
    state = repository.get_simulation_state()
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Simulation state is not initialized. "
                "Run scripts/init_database.py first."
            ),
        )
    return state


@router.get(
    "/status",
    response_model=SimulationStateResponse,
    summary="Read the synthetic-data worker state",
)
def simulation_status(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    try:
        return _require_state(repository)
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not read simulation state",
        ) from error


@router.post(
    "/start",
    response_model=SimulationStateResponse,
    summary="Allow the worker to generate transactions",
)
def start_simulation(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    try:
        _require_state(repository)
        return repository.update_simulation_state(
            status="running",
            last_error=None,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not start the simulation",
        ) from error


@router.post(
    "/pause",
    response_model=SimulationStateResponse,
    summary="Pause transaction generation",
)
def pause_simulation(
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    try:
        _require_state(repository)
        return repository.update_simulation_state(status="paused")
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not pause the simulation",
        ) from error


@router.patch(
    "/speed",
    response_model=SimulationStateResponse,
    summary="Change real-time delay or virtual-time step",
)
def change_simulation_speed(
    request: SimulationSpeedRequest,
    repository: CoffeeShopRepository = Depends(get_repository),
) -> dict:
    changes = request.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Provide tick_seconds, virtual_minutes_per_tick, or both"
            ),
        )

    try:
        _require_state(repository)
        return repository.update_simulation_state(**changes)
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not update simulation speed",
        ) from error
