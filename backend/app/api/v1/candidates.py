import uuid

from fastapi import APIRouter, Query

from app.api.deps import CandidateServiceDep
from app.schemas.candidate import CandidateDetail, CandidateOut, CandidatePage
from app.schemas.common import Verdict
from app.schemas.run import ReviewCreate

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("", response_model=CandidatePage)
async def list_candidates(
    service: CandidateServiceDep,
    verdict: Verdict | None = None,
    run_id: uuid.UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Ranked candidates, best confidence first."""
    return await service.list_candidates(
        verdict=verdict.value if verdict else None,
        run_id=run_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{candidate_id}", response_model=CandidateDetail)
async def get_candidate(candidate_id: uuid.UUID, service: CandidateServiceDep):
    """Full candidate, including plot data for Drishti."""
    return await service.get_candidate(candidate_id)


@router.post("/{candidate_id}/review", response_model=CandidateOut)
async def review_candidate(
    candidate_id: uuid.UUID,
    data: ReviewCreate,
    service: CandidateServiceDep,
):
    """A reviewer accepts or rejects a candidate."""
    return await service.review(candidate_id, data)


@router.post(
    "/{candidate_id}/investigate",
    response_model=CandidateDetail,
)
async def investigate_candidate(
    candidate_id: uuid.UUID,
    service: CandidateServiceDep,
):
    """Run the Investigator: catalogue checks, then rule-based assessment."""
    return await service.investigate(candidate_id)
