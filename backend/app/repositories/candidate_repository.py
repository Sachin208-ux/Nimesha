import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Candidate, Review


class CandidateRepository:
    """Database access for candidates and reviews."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(
        self,
        *,
        verdict: str | None = None,
        run_id: uuid.UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[Candidate], int]:
        """Return one page of candidates, best first, plus the total count."""
        query = select(Candidate)
        count_query = select(func.count()).select_from(Candidate)

        if verdict:
            query = query.where(Candidate.verdict == verdict)
            count_query = count_query.where(Candidate.verdict == verdict)
        if run_id:
            query = query.where(Candidate.run_id == run_id)
            count_query = count_query.where(Candidate.run_id == run_id)

        query = (
            query.order_by(
                Candidate.confidence.desc().nulls_last(),
                Candidate.snr.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        items = (await self.session.execute(query)).scalars().all()
        total = (await self.session.execute(count_query)).scalar_one()
        return items, total

    async def get(self, candidate_id: uuid.UUID) -> Candidate | None:
        return await self.session.get(Candidate, candidate_id)

    async def add_review(
        self, candidate: Candidate, decision: str, note: str | None
    ) -> Review:
        review = Review(candidate_id=candidate.id, decision=decision, note=note)
        candidate.review_status = "accepted" if decision == "accept" else "rejected"
        self.session.add(review)
        await self.session.flush()
        return review
