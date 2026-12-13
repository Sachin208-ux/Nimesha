import csv
import io
import json
import uuid
from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse, Response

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


@router.get("/export")
async def export_candidates(
    service: CandidateServiceDep,
    format: Literal["csv", "json"] = "csv",
) -> Response:
    """Download all candidates as CSV or JSON."""
    first_page = await service.list_candidates(
        verdict=None,
        run_id=None,
        limit=200,
        offset=0,
    )
    candidates = list(first_page.items)
    for offset in range(200, first_page.total, 200):
        page = await service.list_candidates(
            verdict=None,
            run_id=None,
            limit=200,
            offset=offset,
        )
        candidates.extend(page.items)

    rows = [candidate.model_dump(mode="json") for candidate in candidates]
    if format == "json":
        return JSONResponse(
            content=rows,
            headers={"Content-Disposition": 'attachment; filename="nimesha-candidates.json"'},
        )

    output = io.StringIO(newline="")
    fieldnames = list(CandidateOut.model_fields)
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: json.dumps(value, separators=(",", ":"), ensure_ascii=False)
                if isinstance(value, (dict, list))
                else value
                for key, value in row.items()
            }
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="nimesha-candidates.csv"'},
    )


@router.post("/{candidate_id}/investigate")
async def investigate_candidate(
    candidate_id: uuid.UUID,
    service: CandidateServiceDep,
) -> dict:
    """Run catalogue checks and apply the investigator's fixed-rule assessment."""
    return await service.investigate_candidate(candidate_id)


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
