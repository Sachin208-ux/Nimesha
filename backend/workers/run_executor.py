"""Execute a run in the background: one Ray task per star, results saved to PostgreSQL."""

import asyncio
import uuid
from dataclasses import asdict
from datetime import UTC, datetime

import ray
from redis.asyncio import Redis
from sqlalchemy import select

from agents.explainer import explain
from app.core.config import BACKEND_DIR, get_settings
from app.core.database import SessionLocal
from app.core.events import SyncPublisher, channel, make_event
from app.core.logging import log
from app.models import Candidate, Run, RunEvent
from notifications.email import build_run_email, send_email

_background_tasks: set[asyncio.Task] = set()


def _ensure_ray() -> None:
    if not ray.is_initialized():
        ray.init(
            ignore_reinit_error=True,
            include_dashboard=False,
            log_to_driver=False,
            runtime_env={"env_vars": {"PYTHONPATH": str(BACKEND_DIR)}},
        )


@ray.remote
def process_star_task(
    star_id: str,
    mission: str,
    run_id: str,
    redis_url: str,
) -> dict:
    from pipeline.orchestrator import process_star

    result = process_star(
        star_id,
        mission,
        on_event=SyncPublisher(redis_url, run_id),
    )
    return asdict(result)


def launch_run(run_id: uuid.UUID) -> None:
    """Start a run without blocking the API request."""
    task = asyncio.create_task(execute_run(run_id))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def _publish(
    redis: Redis,
    run_id: uuid.UUID,
    event_type: str,
    **payload,
) -> None:
    await redis.publish(
        channel(run_id),
        make_event(event_type, **payload),
    )


async def _save_star_result(run_id: uuid.UUID, result: dict) -> None:
    saved: list[tuple[uuid.UUID, dict]] = []
    async with SessionLocal() as session:
        run = await session.get(Run, run_id)
        for candidate in result["candidates"]:
            plots = candidate.pop("plots", None)
            row = Candidate(
                run_id=run_id,
                star_id=candidate["star_id"],
                mission=candidate["mission"],
                period_days=candidate["period_days"],
                t0=candidate["t0"],
                depth_ppm=candidate["depth_ppm"],
                duration_hours=candidate["duration_hours"],
                rp_earth=candidate["rp_earth"],
                snr=candidate["snr"],
                sde=candidate["sde"],
                star_radius=candidate["star_radius"],
                star_mass=candidate["star_mass"],
                star_teff=candidate["star_teff"],
                plots=plots,
                verdict=candidate["verdict"],
                confidence=candidate["confidence"],
                tests=candidate["tests"],
                explanation=candidate["explanation"],
            )
            session.add(row)
            await session.flush()
            saved.append((row.id, {**candidate, "plots": plots}))
        run.processed_stars += 1
        run.candidates_found += len(result["candidates"])
        session.add(
            RunEvent(
                run_id=run_id,
                type="star_done",
                payload={
                    "star": result["star_id"],
                    "candidates": len(result["candidates"]),
                    "error": result["error"],
                },
            )
        )
        await session.commit()

    # Explainer agent runs only AFTER science is safely stored.
    for candidate_id, data in saved:
        note, source = await asyncio.to_thread(explain, data)
        async with SessionLocal() as session:
            row = await session.get(Candidate, candidate_id)
            row.explanation = note
            row.tests = {
                **(row.tests or {}),
                "explanation_source": source,
            }
            await session.commit()


async def execute_run(run_id: uuid.UUID) -> None:
    settings = get_settings()
    redis = Redis.from_url(settings.redis_url)
    try:
        async with SessionLocal() as session:
            run = await session.get(Run, run_id)
            run.status = "running"
            await session.commit()
            star_ids, mission = list(run.star_ids), run.mission

        await _publish(
            redis,
            run_id,
            "run_started",
            total_stars=len(star_ids),
        )
        await asyncio.to_thread(_ensure_ray)

        pending = [
            process_star_task.remote(
                star,
                mission,
                str(run_id),
                settings.redis_url,
            )
            for star in star_ids
        ]
        while pending:
            done, pending = await asyncio.to_thread(
                ray.wait,
                pending,
                num_returns=1,
            )
            result = await asyncio.to_thread(ray.get, done[0])
            await _save_star_result(run_id, result)
            await _publish(
                redis,
                run_id,
                "progress",
                star=result["star_id"],
                candidates=len(result["candidates"]),
                error=result["error"],
            )

        async with SessionLocal() as session:
            run = await session.get(Run, run_id)
            run.status = "completed"
            run.finished_at = datetime.now(UTC)
            found = run.candidates_found
            session.add(
                RunEvent(
                    run_id=run_id,
                    type="run_complete",
                    payload={"candidates_found": found},
                )
            )
            await session.commit()
        # One summary email per run (skipped automatically if SMTP isn't configured)
        async with SessionLocal() as session:
            rows = (
                await session.execute(
                    select(Candidate).where(
                        Candidate.run_id == run_id
                    )
                )
            ).scalars().all()
            candidates = [
                {
                    key: getattr(row, key)
                    for key in (
                        "star_id",
                        "period_days",
                        "rp_earth",
                        "verdict",
                        "confidence",
                        "explanation",
                    )
                }
                for row in rows
            ]
        subject, body = build_run_email(
            str(run_id),
            star_ids,
            candidates,
            settings.alert_min_confidence,
        )
        sent = await asyncio.to_thread(
            send_email,
            subject,
            body,
        )
        await _publish(
            redis,
            run_id,
            "email",
            sent=sent,
        )
        await _publish(
            redis,
            run_id,
            "run_complete",
            candidates_found=found,
        )

    except Exception as exc:
        log.error("run_failed", run_id=str(run_id), error=str(exc))
        async with SessionLocal() as session:
            run = await session.get(Run, run_id)
            if run is not None:
                run.status = "failed"
                run.error = str(exc)
                run.finished_at = datetime.now(UTC)
                await session.commit()
        await _publish(
            redis,
            run_id,
            "run_failed",
            message=str(exc),
        )
    finally:
        await redis.aclose()
