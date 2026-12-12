import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.models import Run
from app.repositories.run_repository import RunRepository
from app.schemas.run import RunCreate
from workers.run_executor import launch_run


class RunService:
    """Business rules for search runs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.runs = RunRepository(session)

    async def start_run(self, data: RunCreate) -> Run:
        # Trim spaces and remove duplicates, keeping the original order
        star_ids = list(dict.fromkeys(s.strip() for s in data.star_ids if s.strip()))
        if not star_ids:
            raise AppError("No valid star IDs were provided.")

        run = await self.runs.create(
            mission=data.mission.value,
            star_ids=star_ids,
            goal=data.goal,
        )
        await self.session.commit()
        launch_run(run.id)
        return run

    async def get_run(self, run_id: uuid.UUID) -> Run:
        run = await self.runs.get(run_id)
        if run is None:
            raise NotFoundError(f"Run {run_id} not found.")
        return run

    async def list_runs(self, limit: int = 20) -> Sequence[Run]:
        return await self.runs.list_recent(limit)
