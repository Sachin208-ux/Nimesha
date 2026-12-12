"""Download Kepler/K2/TESS light curves from MAST, with a local Parquet cache."""

from pathlib import Path

import lightkurve as lk
import numpy as np
import pandas as pd
from tenacity import (
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import get_settings
from app.core.logging import log

# Preferred pipelines per mission, best first
PIPELINE_AUTHORS = {
    "Kepler": ["Kepler"],
    "K2": ["K2SFF", "EVEREST", "K2"],  # remove K2 roll noise
    "TESS": ["SPOC", "QLP"],
}


class LightCurveNotFound(Exception):
    """No light curve exists for this star and mission."""


def _cache_path(star_id: str, mission: str) -> Path:
    safe_name = star_id.strip().replace(" ", "_").replace("/", "_")
    return Path(get_settings().data_cache_dir) / mission.lower() / f"{safe_name}.parquet"


def _to_array(quantity) -> np.ndarray:
    """Turn a lightkurve column into a plain float array (NaN for masked values)."""
    values = quantity.value
    if hasattr(values, "filled"):
        values = values.filled(np.nan)
    return np.asarray(values, dtype=float)


def _lc_to_frame(lc) -> pd.DataFrame:
    """Turn a lightkurve LightCurve into a clean DataFrame."""
    df = pd.DataFrame(
        {
            "time": _to_array(lc.time),
            "flux": _to_array(lc.flux),
            "flux_err": _to_array(lc.flux_err),
        }
    )
    # Only time and flux are required. Never drop rows just because flux_err is missing.
    df = df.dropna(subset=["time", "flux"])
    if df.empty:
        return df

    if df["flux_err"].isna().all():
        # Some community pipelines (e.g. K2SFF) ship no error bars:
        # estimate them from the point-to-point scatter.
        diffs = np.abs(np.diff(df["flux"].to_numpy()))
        df["flux_err"] = float(np.nanmedian(diffs) * 1.4826 / np.sqrt(2))
    else:
        df["flux_err"] = df["flux_err"].fillna(df["flux_err"].median())
    return df


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=8),
    retry=retry_if_not_exception_type(LightCurveNotFound),
    reraise=True,
)
def _download(star_id: str, mission: str, max_files: int) -> pd.DataFrame:
    """Try each preferred pipeline in order; use the first that gives real data."""
    for author in [*PIPELINE_AUTHORS[mission], None]:
        if author:
            search = lk.search_lightcurve(star_id, mission=mission, author=author)
        else:
            search = lk.search_lightcurve(star_id, mission=mission)
        if len(search) == 0:
            continue

        try:
            collection = search[:max_files].download_all(quality_bitmask="default")
            df = _lc_to_frame(collection.stitch())
        except Exception as exc:
            log.warning(
                "lightcurve_source_failed",
                star=star_id,
                author=author,
                error=str(exc),
            )
            continue

        if len(df) > 100:
            log.info(
                "lightcurve_source",
                star=star_id,
                author=author or "any",
                points=len(df),
            )
            return df
        log.warning("lightcurve_source_empty", star=star_id, author=author)

    raise LightCurveNotFound(f"No usable {mission} light curve found for {star_id}.")


def fetch_light_curve(
    star_id: str,
    mission: str,
    max_files: int = 4,
    refresh: bool = False,
) -> pd.DataFrame:
    """Return a cleaned, normalised light curve: columns time, flux, flux_err."""
    path = _cache_path(star_id, mission)

    if path.exists() and not refresh:
        log.info("lightcurve_cache_hit", star=star_id, mission=mission)
        return pd.read_parquet(path)

    log.info(
        "lightcurve_download",
        star=star_id,
        mission=mission,
        max_files=max_files,
    )
    df = _download(star_id, mission, max_files)

    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    log.info("lightcurve_cached", star=star_id, points=len(df), path=str(path))
    return df
