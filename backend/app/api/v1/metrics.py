import json

from fastapi import APIRouter

from app.core.config import BACKEND_DIR

router = APIRouter(tags=["pramana"])
PRAMANA_DIR = BACKEND_DIR / "data" / "pramana"


def _load(name: str) -> dict | None:
    path = PRAMANA_DIR / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else None


@router.get("/metrics")
async def get_metrics():
    """Pramana results: measured, never claimed."""
    return {
        "injection_recovery": _load("injection_recovery"),
        "known_planet_recovery": _load("known_planets"),
        "classifier": _load("classifier"),
        "shape_model": _load("shape_model"),
        "explainer_eval": _load("explainer_eval"),
    }
