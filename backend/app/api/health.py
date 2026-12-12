import psycopg
from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz() -> JSONResponse:
    settings = get_settings()
    database_ok = False
    redis_ok = False

    try:
        database_url = settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)
        with psycopg.connect(database_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                database_ok = cursor.fetchone() == (1,)
    except Exception:
        database_ok = False

    try:
        redis = Redis.from_url(settings.redis_url)
        redis_ok = await redis.ping()
        await redis.aclose()
    except Exception:
        redis_ok = False

    is_ready = database_ok and redis_ok
    payload = {
        "status": "ready" if is_ready else "not_ready",
        "database": "ok" if database_ok else "error",
        "redis": "ok" if redis_ok else "error",
    }
    response_status = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=response_status, content=payload)
