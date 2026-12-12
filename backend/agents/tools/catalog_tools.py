"""Investigator tools: real queries to SIMBAD, ESA Gaia DR3 and NASA Exoplanet Archive.

Each tool returns {"tool", "ok", "finding", "data"} and never raises.
"""

import re
from functools import lru_cache

import astropy.units as u
import httpx
import numpy as np
from astropy.coordinates import SkyCoord

PIXEL_ARCSEC = {"Kepler": 4.0, "K2": 4.0, "TESS": 21.0}
SAFE_NAME = re.compile(r"^[A-Za-z0-9 .+\-]{1,40}$")


def _result(
    tool: str,
    ok: bool,
    finding: str,
    data: dict | None = None,
) -> dict:
    return {
        "tool": tool,
        "ok": ok,
        "finding": finding,
        "data": data or {},
    }


def _column(table, name: str):
    """Astroquery versions differ in column-name case."""
    for col in table.colnames:
        if col.lower() == name.lower():
            return table[col]
    raise KeyError(name)


@lru_cache(maxsize=128)
def _simbad_otype(star_id: str) -> str | None:
    from astroquery.simbad import Simbad

    simbad = Simbad()
    simbad.add_votable_fields("otype")
    table = simbad.query_object(star_id)
    if table is not None and len(table):
        return str(_column(table, "otype")[0])
    return None


def simbad_object_type(star_id: str, candidate: dict) -> dict:
    tool = "simbad_object_type"
    try:
        otype = _simbad_otype(star_id)
    except Exception as exc:
        return _result(
            tool,
            False,
            f"SIMBAD unavailable ({type(exc).__name__})",
        )
    if otype is None:
        return _result(
            tool,
            True,
            f"{star_id} not found in SIMBAD",
            {"otype": None, "is_binary": False},
        )
    is_binary = any(
        tag in otype.lower()
        for tag in ("eb", "eclbin")
    )
    finding = f"SIMBAD classifies {star_id} as '{otype}'"
    if is_binary:
        finding += ", a catalogued eclipsing binary"
    return _result(
        tool,
        True,
        finding,
        {"otype": otype, "is_binary": is_binary},
    )


def gaia_neighbours(star_id: str, candidate: dict) -> dict:
    tool = "gaia_neighbours"
    try:
        from astroquery.gaia import Gaia

        Gaia.MAIN_GAIA_TABLE = "gaiadr3.gaia_source"
        Gaia.ROW_LIMIT = 50
        radius = 3 * PIXEL_ARCSEC.get(
            candidate.get("mission", "TESS"),
            21.0,
        )
        coord = SkyCoord.from_name(star_id)
        table = Gaia.cone_search_async(
            coord,
            radius=radius * u.arcsec,
        ).get_results()
        if not table or len(table) == 0:
            return _result(
                tool,
                True,
                "No Gaia sources found",
                {"neighbours": 0},
            )

        dist_column = "dist"
        if dist_column not in table.colnames:
            raise KeyError(dist_column)
        dist = np.asarray(
            _column(table, dist_column),
            dtype=float,
        ) * 3600
        gmag = np.asarray(
            _column(table, "phot_g_mean_mag"),
            dtype=float,
        )
    except Exception as exc:
        return _result(
            tool,
            False,
            f"Gaia query failed ({type(exc).__name__})",
        )

    finite = np.isfinite(gmag) & np.isfinite(dist)
    dist, gmag = dist[finite], gmag[finite]
    if len(gmag) == 0:
        return _result(
            tool,
            True,
            "No Gaia sources found",
            {"neighbours": 0},
        )

    target = int(np.argmin(dist))
    others = np.delete(np.arange(len(gmag)), target)
    if len(others) == 0:
        return _result(
            tool,
            True,
            f"No other Gaia stars within {radius:.0f}\"",
            {"neighbours": 0},
        )

    flux = 10 ** (-0.4 * gmag)
    fractions = flux[others] / flux.sum()
    worst = float(fractions.max())
    depth = float(candidate.get("depth_ppm", 0)) / 1e6
    could_cause = worst > depth
    finding = (
        f"{len(others)} neighbour(s) within {radius:.0f}\"; "
        f"brightest supplies {worst * 100:.2f}% of the light"
    )
    finding += (
        ", enough to cause this dip if it were an eclipsing binary"
        if could_cause
        else ", too faint to cause this dip"
    )
    return _result(
        tool,
        True,
        finding,
        {
            "neighbours": int(len(others)),
            "max_light_fraction": round(worst, 5),
            "neighbour_could_cause_dip": bool(could_cause),
        },
    )


def known_planets(star_id: str, candidate: dict) -> dict:
    tool = "known_planets"
    if not SAFE_NAME.match(star_id):
        return _result(
            tool,
            False,
            "Star name rejected by safety check",
        )
    try:
        query = (
            "SELECT pl_name,pl_orbper,pl_rade "
            "FROM pscomppars "
            "WHERE hostname = '"
            + star_id.replace("'", "''")
            + "'"
        )
        response = httpx.get(
            "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
            params={"query": query, "format": "csv"},
            timeout=30.0,
        )
        response.raise_for_status()
        import csv
        import io

        table = list(
            csv.DictReader(io.StringIO(response.text))
        )
    except Exception as exc:
        return _result(
            tool,
            False,
            f"Exoplanet Archive query failed "
            f"({type(exc).__name__})",
        )

    planets = []
    for row in table:
        try:
            period = float(row["pl_orbper"])
        except (TypeError, ValueError):
            continue
        if np.isfinite(period):
            planets.append(
                {
                    "name": str(row["pl_name"]),
                    "period": period,
                }
            )

    period = float(candidate.get("period_days", 0))
    match = next(
        (
            planet
            for planet in planets
            if period
            and abs(planet["period"] - period) / planet["period"] < 0.01
        ),
        None,
    )

    if match:
        finding = (
            f"Matches the published planet {match['name']} "
            f"(P = {match['period']:.4f} d)"
        )
    elif planets:
        listed = ", ".join(
            f"{planet['name']} ({planet['period']:.2f} d)"
            for planet in planets
        )
        finding = (
            f"Host has published planet(s) {listed}, "
            "but none at this period"
        )
    else:
        finding = "No published planets for this host"
    return _result(
        tool,
        True,
        finding,
        {
            "published_planets": planets,
            "matches_published": (
                match["name"] if match else None
            ),
        },
    )


TOOLS = {
    "simbad_object_type": simbad_object_type,
    "gaia_neighbours": gaia_neighbours,
    "known_planets": known_planets,
}
