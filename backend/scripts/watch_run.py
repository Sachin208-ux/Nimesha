"""Start a run through the API and watch its live events over the WebSocket."""

import asyncio
import json
import os
import sys

import httpx
import websockets

API = os.environ.get("NIMESHA_API", "http://localhost:8000")


async def main(mission: str, stars: list[str]) -> None:
    async with httpx.AsyncClient(base_url=API, timeout=30) as client:
        response = await client.post(
            "/api/v1/runs",
            json={"star_ids": stars, "mission": mission},
        )
        response.raise_for_status()
        run = response.json()
    print(f"Run {run['id']} started for {stars}\n")

    ws_url = API.replace("http", "ws", 1) + (
        f"/api/v1/ws/runs/{run['id']}"
    )
    async with websockets.connect(ws_url) as ws:
        async for message in ws:
            event = json.loads(message)
            details = {
                key: value
                for key, value in event.items()
                if key not in ("type", "ts")
            }
            print(f"[{event['type']}] {details}")
            if event["type"] in ("run_complete", "run_failed"):
                break

    async with httpx.AsyncClient(base_url=API, timeout=30) as client:
        page = (
            await client.get(
                "/api/v1/candidates",
                params={"run_id": run["id"]},
            )
        ).json()
    print(f"\nSaved in database: {page['total']} candidate(s)")
    for candidate in page["items"]:
        print(
            f"  {candidate['star_id']}: "
            f"period_days={candidate['period_days']:.4f}, "
            f"verdict={candidate['verdict']}, "
            f"confidence={candidate['confidence']}, "
            f"cnn_global={candidate['cnn_global']}"
        )


if __name__ == "__main__":
    mission = sys.argv[1] if len(sys.argv) > 1 else "Kepler"
    stars = sys.argv[2:] or ["Kepler-10"]
    asyncio.run(main(mission, stars))
