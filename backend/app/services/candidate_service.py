import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from agents.explainer import template_explanation
from agents.investigator import investigate
from app.core.errors import ConflictError, NotFoundError
from app.models import Candidate
from app.repositories.candidate_repository import CandidateRepository
from app.schemas.candidate import CandidateOut, CandidatePage
from app.schemas.run import ReviewCreate


class CandidateService:
    """Business rules for candidates and human review."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.candidates = CandidateRepository(session)

    async def list_candidates(
        self,
        *,
        verdict: str | None,
        run_id: uuid.UUID | None,
        limit: int,
        offset: int,
    ) -> CandidatePage:
        items, total = await self.candidates.list(
            verdict=verdict,
            run_id=run_id,
            limit=limit,
            offset=offset,
        )
        return CandidatePage(
            items=[CandidateOut.model_validate(candidate) for candidate in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_candidate(self, candidate_id: uuid.UUID) -> Candidate:
        candidate = await self.candidates.get(candidate_id)
        if candidate is None:
            raise NotFoundError(f"Candidate {candidate_id} not found.")
        return candidate

    async def investigate_candidate(self, candidate_id: uuid.UUID) -> dict:
        candidate = await self.get_candidate(candidate_id)
        if candidate.review_status != "pending":
            raise ConflictError(
                f"Candidate already {candidate.review_status}; investigation is locked."
            )
        evidence = {
            "star_id": candidate.star_id,
            "mission": candidate.mission,
            "period_days": candidate.period_days,
            "depth_ppm": candidate.depth_ppm,
            "rp_earth": candidate.rp_earth,
            "verdict": candidate.verdict,
            "confidence": candidate.confidence,
            "tests": candidate.tests or {},
        }
        result = await asyncio.to_thread(investigate, evidence)

        candidate.verdict = result["verdict_after"]
        candidate.confidence = result["confidence_after"]
        candidate.explanation = template_explanation(
            star_id=candidate.star_id,
            period_days=candidate.period_days,
            depth_ppm=candidate.depth_ppm,
            duration_hours=candidate.duration_hours,
            rp_earth=candidate.rp_earth,
            snr=candidate.snr,
            verdict=candidate.verdict,
            confidence=candidate.confidence,
            tests=candidate.tests or {},
        )
        await self.session.commit()
        await self.session.refresh(candidate)

        result["changed"] = (
            result["verdict_before"] != candidate.verdict
            or result["confidence_before"] != candidate.confidence
        )
        result["summary"] = "; ".join(result["notes"])
        result["steps"] = [
            {**step, "result": step.get("finding", "")} for step in result["steps"]
        ]
        return result

    async def review(self, candidate_id: uuid.UUID, data: ReviewCreate) -> Candidate:
        candidate = await self.get_candidate(candidate_id)
        if candidate.review_status != "pending":
            raise ConflictError(f"Candidate already {candidate.review_status}.")

        await self.candidates.add_review(candidate, data.decision, data.note)
        await self.session.commit()
        await self.session.refresh(candidate)
        # Phase 6: this verdict also feeds the Viveka retraining loop
        return candidate
