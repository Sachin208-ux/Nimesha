"""Viveka (discernment), part 1: five physics tests + rule-based reason codes."""

from dataclasses import asdict, dataclass

import numpy as np

from pipeline.fitting.transit_fit import TransitFit, fold

MAD_TO_SIGMA = 1.4826

# Known spacecraft periodicities (days) that create fake "transits"
SYSTEMATIC_PERIODS = {
    "TESS": [13.7, 6.85, 27.4],
    "K2": [0.2452, 0.4904],
    "Kepler": [93.0, 372.5],
}


@dataclass
class PhysicsResult:
    odd_even_ratio: float | None
    odd_even_sigma: float | None
    secondary_depth_ppm: float | None
    secondary_snr: float | None
    secondary_ratio: float | None
    v_shape_score: float | None
    density_ratio: float | None
    depth_stability_pct: float | None
    n_transits_with_data: int
    sys_period_match: bool
    reasons: list[str]
    verdict: str
    confidence: int

    def tests_dict(self) -> dict:
        data = asdict(self)
        data.pop("verdict")
        data.pop("confidence")
        return data


def _depth(values: np.ndarray) -> tuple[float | None, float | None]:
    if len(values) < 3:
        return None, None
    depth = 1 - float(np.median(values))
    error = float(
        np.median(np.abs(values - np.median(values)))
        * MAD_TO_SIGMA
        / np.sqrt(len(values))
    )
    return depth, error


def run_physics_tests(
    time: np.ndarray,
    flat: np.ndarray,
    period: float,
    t0: float,
    duration: float,
    fit: TransitFit,
    star_radius: float | None,
    star_mass: float | None,
    mission: str,
    snr: float,
) -> PhysicsResult:
    phase = fold(time, period, t0)
    core = np.abs(phase) < 0.25 * duration
    epoch = np.round((time - t0) / period).astype(int)
    reasons: list[str] = []

    epoch_depths: dict[int, float] = {}
    for e in np.unique(epoch[core]):
        d, _ = _depth(flat[core & (epoch == e)])
        if d is not None:
            epoch_depths[int(e)] = d

    odd = np.array([d for e, d in epoch_depths.items() if e % 2 == 1])
    even = np.array([d for e, d in epoch_depths.items() if e % 2 == 0])
    odd_even_ratio = odd_even_sigma = None
    if len(odd) >= 2 and len(even) >= 2 and even.mean() > 0:
        odd_even_ratio = float(odd.mean() / even.mean())
        error = np.hypot(
            odd.std(ddof=1) / np.sqrt(len(odd)),
            even.std(ddof=1) / np.sqrt(len(even)),
        )
        odd_even_sigma = (
            float(abs(odd.mean() - even.mean()) / error)
            if error > 0
            else None
        )

    secondary_zone = (
        np.abs(np.abs(phase) - 0.5 * period) < 0.5 * duration
    )
    baseline_zone = (
        (np.abs(phase) > 1.5 * duration) & ~secondary_zone
    )
    secondary_depth_ppm = secondary_snr = None
    if secondary_zone.sum() >= 3 and baseline_zone.sum() >= 10:
        sec = flat[secondary_zone]
        d_sec = float(
            np.median(flat[baseline_zone]) - np.median(sec)
        )
        e_sec = float(
            np.median(np.abs(sec - np.median(sec)))
            * MAD_TO_SIGMA
            / np.sqrt(len(sec))
        )
        secondary_depth_ppm = d_sec * 1e6
        secondary_snr = d_sec / e_sec if e_sec > 0 else None

    impact = fit.a_rs * np.cos(np.radians(fit.inc))
    grazing_limit = max(1 - fit.rp_rs, 1e-6)
    is_grazing = impact > grazing_limit
    v_shape_score = float(
        np.clip(impact / grazing_limit, 0, 1)
    )

    secondary_ratio = None
    if secondary_depth_ppm is not None and fit.depth_ppm > 0:
        secondary_ratio = float(
            secondary_depth_ppm / fit.depth_ppm
        )

    density_ratio = None
    if star_radius and star_mass:
        rho_fit = (
            (fit.a_rs / 215.03) ** 3
            / (period / 365.25) ** 2
        )
        rho_catalogue = star_mass / star_radius**3
        density_ratio = float(rho_fit / rho_catalogue)

    depths = list(epoch_depths.values())
    n_transits = len(depths)
    depth_stability_pct = None
    if n_transits >= 3 and np.mean(depths) > 0:
        depth_stability_pct = float(
            np.std(depths) / np.mean(depths) * 100
        )

    sys_period_match = any(
        abs(period - p) / p < 0.01
        for p in SYSTEMATIC_PERIODS.get(mission, [])
    )

    is_eb = False
    if (
        odd_even_sigma is not None
        and odd_even_sigma > 3
        and odd_even_ratio is not None
        and abs(odd_even_ratio - 1) > 0.2
    ):
        is_eb = True
        reasons.append(
            f"Odd and even transit depths differ "
            f"({odd_even_sigma:.1f} sigma)"
        )
    if (
        secondary_snr is not None
        and secondary_snr > 4
        and secondary_ratio is not None
        and secondary_ratio > 0.10
    ):
        is_eb = True
        reasons.append(
            f"Secondary eclipse at phase 0.5 "
            f"({secondary_depth_ppm:.0f} ppm)"
        )
    if is_grazing:
        is_eb = True
        reasons.append("V-shaped, grazing eclipse")
    if fit.rp_rs > 0.3:
        is_eb = True
        reasons.append(
            f"Companion too large for a planet "
            f"(Rp/R* = {fit.rp_rs:.2f})"
        )

    is_sys = sys_period_match or n_transits < 2
    if sys_period_match:
        reasons.append(
            f"Period matches a known {mission} spacecraft systematic"
        )
    if n_transits < 2:
        reasons.append("Fewer than 2 transits with usable data")

    is_spot = (
        depth_stability_pct is not None
        and depth_stability_pct > 50
    )
    if is_spot:
        reasons.append(
            f"Depth varies strongly between transits "
            f"({depth_stability_pct:.0f}%)"
        )

    verdict = (
        "EB"
        if is_eb
        else "SYS"
        if is_sys
        else "SPOT"
        if is_spot
        else "PC"
    )

    score = 1 / (1 + np.exp(-(snr - 10) / 4))
    if is_eb:
        score *= 0.15
    if is_sys:
        score *= 0.2
    if is_spot:
        score *= 0.4
    if density_ratio is not None and not 0.2 < density_ratio < 5:
        score *= 0.6
        reasons.append(
            f"Transit implies an unusual stellar density "
            f"({density_ratio:.2f}x catalogue)"
        )
    if verdict == "PC" and not reasons:
        reasons.append("Passed all five physics tests")

    return PhysicsResult(
        odd_even_ratio=odd_even_ratio,
        odd_even_sigma=odd_even_sigma,
        secondary_depth_ppm=secondary_depth_ppm,
        secondary_snr=secondary_snr,
        secondary_ratio=secondary_ratio,
        v_shape_score=v_shape_score,
        density_ratio=density_ratio,
        depth_stability_pct=depth_stability_pct,
        n_transits_with_data=n_transits,
        sys_period_match=sys_period_match,
        reasons=reasons,
        verdict=verdict,
        confidence=int(round(100 * min(score, 0.99))),
    )
