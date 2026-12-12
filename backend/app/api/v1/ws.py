import json
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.events import channel

router = APIRouter(tags=["live"])
FINAL_EVENTS = {"run_complete", "run_failed"}


@router.websocket("/ws/runs/{run_id}")
async def run_events(websocket: WebSocket, run_id: uuid.UUID):
    """Stream a run's live events to the browser."""
    await websocket.accept()
    redis = Redis.from_url(get_settings().redis_url)
    pubsub = redis.pubsub()
    await pubsub.subscribe(channel(run_id))
    try:
        while True:
            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=1.0,
            )
            if message is None:
                continue
            data = message["data"]
            text = data.decode() if isinstance(data, bytes) else str(data)
            await websocket.send_text(text)
            if json.loads(text).get("type") in FINAL_EVENTS:
                break
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel(run_id))
        await pubsub.aclose()
        await redis.aclose()
        try:
            await websocket.close()
        except (RuntimeError, WebSocketDisconnect):
            pass
