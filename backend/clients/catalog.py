"""Host-star properties from the TESS Input Catalog (covers Kepler and K2 stars too)."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from astroquery.mast import Catalogs

from app.core.config import get_settings
from app.core.logging import log


@dataclass
class StarParams:
    radius: float | None  # solar radii
    mass: float | None  # solar masses
    teff: float | None  # kelvin
    tic_id: str | None
    source: str


def _cache_path(star_id: str) -> Path:
    safe = star_id.strip().replace(" ", "_").replace("/", "_")
    return Path(get_settings().data_cache_dir) / "stars" / f"{safe}.json"


def _positive(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) and number > 0 else None


def get_star_params(star_id: str) -> StarParams:
    path = _cache_path(star_id)
    if path.exists():
        return StarParams(**json.loads(path.read_text()))

    try:
        table = Catalogs.query_object(
            star_id,
            radius=0.002,
            catalog="TIC",
        )  # degrees (~7")
        if len(table) == 0:
            raise ValueError("no TIC match")
        row = table[int(np.argmin(table["dstArcSec"]))]
        params = StarParams(
            radius=_positive(row["rad"]),
            mass=_positive(row["mass"]),
            teff=_positive(row["Teff"]),
            tic_id=str(row["ID"]),
            source="TIC",
        )
    except Exception as exc:
        log.warning("star_lookup_failed", star=star_id, error=str(exc))
        return StarParams(None, None, None, None, "unavailable")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(params)))
    return params
