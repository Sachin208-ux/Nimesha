import uuid

from fastapi import APIRouter, Query

from app.api.deps import RunServiceDep
from app.schemas.run import RunCreate, RunOut

router = APIRouter(prefix="/runs", tags=["runs"])


@router.post("", response_model=RunOut, status_code=201)
async def create_run(data: RunCreate, service: RunServiceDep):
    """Start a new search over one or more stars."""
    return await service.start_run(data)


@router.get("", response_model=list[RunOut])
async def list_runs(
    service: RunServiceDep,
    limit: int = Query(20, ge=1, le=100),
):
    """Most recent runs first."""
    return await service.list_runs(limit)


@router.get("/{run_id}", response_model=RunOut)
async def get_run(run_id: uuid.UUID, service: RunServiceDep):
    """Status and progress of one run."""
    return await service.get_run(run_id)
