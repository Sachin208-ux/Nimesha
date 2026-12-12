import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Run


class RunRepository:
    """Database access for runs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, *, mission: str, star_ids: list[str], goal: str | None) -> Run:
        run = Run(
            mission=mission,
            star_ids=star_ids,
            goal=goal,
            total_stars=len(star_ids),
            status="queued",
            processed_stars=0,
            candidates_found=0,
        )
        self.session.add(run)
        await self.session.flush()
        await self.session.refresh(run)
        return run

    async def get(self, run_id: uuid.UUID) -> Run | None:
        return await self.session.get(Run, run_id)

    async def list_recent(self, limit: int = 20) -> Sequence[Run]:
        result = await self.session.execute(
            select(Run).order_by(Run.created_at.desc()).limit(limit)
        )
        return result.scalars().all()
