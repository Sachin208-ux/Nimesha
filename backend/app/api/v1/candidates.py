import csv
import io
import json
import uuid
from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response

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


EXPORT_FIELDS = [
    "star_id",
    "mission",
    "period_days",
    "t0",
    "depth_ppm",
    "duration_hours",
    "rp_earth",
    "snr",
    "sde",
    "star_radius",
    "star_teff",
    "verdict",
    "confidence",
    "review_status",
    "explanation",
]


@router.get("/export")
async def export_candidates(
    service: CandidateServiceDep,
    format: Literal["csv", "json"] = "csv",
    run_id: uuid.UUID | None = None,
    verdict: Verdict | None = None,
):
    """Download candidates as CSV or JSON."""
    page = await service.list_candidates(
        verdict=verdict.value if verdict else None,
        run_id=run_id,
        limit=10000,
        offset=0,
    )
    rows = [
        {
            field: getattr(candidate, field)
            for field in EXPORT_FIELDS
        }
        for candidate in page.items
    ]

    if format == "json":
        return Response(
            json.dumps(rows, default=str, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition":
                'attachment; filename="nimesha_candidates.json"'
            },
        )

    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=EXPORT_FIELDS,
    )
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition":
            'attachment; filename="nimesha_candidates.csv"'
        },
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
