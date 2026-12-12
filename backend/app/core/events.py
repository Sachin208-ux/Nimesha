"""Live run events, published to Redis pub/sub."""

import json
from datetime import UTC, datetime

import redis


def channel(run_id) -> str:
    return f"nimesha:run:{run_id}"


def make_event(event_type: str, **payload) -> str:
    return json.dumps(
        {
            "type": event_type,
            "ts": datetime.now(UTC).isoformat(),
            **payload,
        },
        default=str,
    )


class SyncPublisher:
    """Used inside Ray workers (plain sync code) to publish pipeline events."""

    def __init__(self, redis_url: str, run_id: str) -> None:
        self.client = redis.Redis.from_url(redis_url)
        self.channel = channel(run_id)

    def __call__(self, event_type: str, **payload) -> None:
        try:
            self.client.publish(self.channel, make_event(event_type, **payload))
        except Exception:
            pass
