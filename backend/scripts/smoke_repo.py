"""Smoke test: create a run in the real database, read it back, then delete it."""

import asyncio
import sys

from app.core.database import SessionLocal
from app.repositories.run_repository import RunRepository


async def main() -> None:
    async with SessionLocal() as session:
        repo = RunRepository(session)

        run = await repo.create(
            mission="TESS",
            star_ids=["Kepler-10", "K2-236"],
            goal=None,
        )
        await session.commit()
        print(f"Created run {run.id} | status={run.status} | stars={run.total_stars}")

        recent = await repo.list_recent()
        print(f"Runs in database: {len(recent)}")

        await session.delete(run)
        await session.commit()
        print("Cleaned up test run.")


if __name__ == "__main__":
    # Windows needs this event loop for async PostgreSQL (psycopg)
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
