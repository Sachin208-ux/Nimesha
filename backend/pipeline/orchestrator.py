"""Run the full science pipeline for one star: fetch -> clean -> search -> fit, multi-planet."""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from wotan import transit_mask

from agents.explainer import template_explanation
from clients.catalog import get_star_params
from clients.mast import fetch_light_curve
from pipeline.anveshana.search import search
from pipeline.fitting.transit_fit import fit_transit
from pipeline.shodhana.clean import clean, window_for_duration
from pipeline.viveka.ml import build_features, fuse, ml_probability
from pipeline.viveka.physics import run_physics_tests
from pipeline.viveka.shape_live import shape_probability

EventFn = Callable[..., None]
MAX_PLOT_POINTS = 2000


@dataclass
class CandidateResult:
    """Everything the database needs for one candidate (vetting comes later)."""

    star_id: str
    mission: str
    period_days: float
    t0: float
    depth_ppm: float
    duration_hours: float
    rp_earth: float | None
    snr: float
    sde: float
    star_radius: float | None
    star_mass: float | None
    star_teff: float | None
    plots: dict
    tests: dict = field(default_factory=dict)
    verdict: str | None = None
    confidence: int | None = None
    cnn_global: float | None = None
    explanation: str | None = None


@dataclass
class StarResult:
    star_id: str
    mission: str
    n_points: int = 0
    candidates: list[CandidateResult] = field(default_factory=list)
    error: str | None = None


def _downsample(
    x: np.ndarray,
    y: np.ndarray,
) -> tuple[list[float], list[float]]:
    step = max(1, int(np.ceil(len(x) / MAX_PLOT_POINTS)))
    return x[::step].tolist(), y[::step].tolist()


def process_star(
    star_id: str,
    mission: str,
    max_planets: int = 3,
    on_event: EventFn | None = None,
) -> StarResult:
    emit = on_event or (lambda event_type, **payload: None)
    result = StarResult(star_id=star_id, mission=mission)

    try:
        emit("stage_started", stage="fetch", star=star_id)
        df = fetch_light_curve(star_id, mission)
        time = df["time"].to_numpy()
        flux = df["flux"].to_numpy()
        result.n_points = len(time)
        star = get_star_params(star_id)
        emit("stage_done", stage="fetch", star=star_id, points=len(time))

        for planet_number in range(1, max_planets + 1):
            emit(
                "stage_started",
                stage="shodhana",
                star=star_id,
                planet=planet_number,
            )
            first_pass = clean(time, flux)
            emit(
                "stage_started",
                stage="anveshana",
                star=star_id,
                planet=planet_number,
            )
            first = search(first_pass.time, first_pass.flat)
            if not first.passes_gate:
                emit(
                    "log",
                    star=star_id,
                    message=f"No further signal above threshold (planet {planet_number}).",
                )
                break

            cleaned = clean(
                time,
                flux,
                window_days=window_for_duration(first.duration),
                ephemeris=(first.period, first.t0, first.duration),
            )
            signal = search(cleaned.time, cleaned.flat)
            if not signal.passes_gate:
                break

            emit(
                "stage_started",
                stage="fit",
                star=star_id,
                planet=planet_number,
            )
            fit = fit_transit(
                cleaned.time,
                cleaned.flat,
                signal.period,
                signal.t0,
                signal.duration,
                signal.depth,
                star_radius=star.radius,
                star_mass=star.mass,
            )
            cnn_global = shape_probability(
                cleaned.time,
                cleaned.flat,
                fit.period,
                fit.t0,
                fit.duration_hours,
            )

            emit(
                "stage_started",
                stage="viveka",
                star=star_id,
                planet=planet_number,
            )
            physics = run_physics_tests(
                cleaned.time,
                cleaned.flat,
                fit.period,
                fit.t0,
                signal.duration,
                fit,
                star.radius,
                star.mass,
                mission,
                signal.snr,
            )
            # Two signals with the same period in one system = one binary's two eclipses.
            for previous_number, previous in enumerate(result.candidates, 1):
                if (
                    abs(previous.period_days - fit.period)
                    / previous.period_days
                    < 0.01
                ):
                    physics.verdict = "EB"
                    physics.confidence = min(physics.confidence, 5)
                    physics.reasons.append(
                        f"Same period as signal #{previous_number}: likely the second "
                        "eclipse of one binary system"
                    )
                    break

            # Viveka part 2: calibrated ML probability, fused with the physics verdict.
            impact = float(fit.a_rs * np.cos(np.radians(fit.inc)))
            ml_prob = ml_probability(
                build_features(
                    period=fit.period,
                    duration_hours=fit.duration_hours,
                    depth_ppm=fit.depth_ppm,
                    impact=impact,
                    snr=signal.snr,
                    star_radius=star.radius,
                    star_mass=star.mass,
                    star_teff=star.teff,
                )
            )
            final_confidence = fuse(physics.verdict, physics.confidence, ml_prob)
            tests = {
                **physics.tests_dict(),
                "physics_confidence": physics.confidence,
                "ml_probability": ml_prob,
            }

            raw_t, raw_f = _downsample(time, flux / np.nanmedian(flux))
            clean_t, clean_f = _downsample(cleaned.time, cleaned.flat)
            candidate = CandidateResult(
                star_id=star_id,
                mission=mission,
                period_days=fit.period,
                t0=fit.t0,
                depth_ppm=fit.depth_ppm,
                duration_hours=fit.duration_hours,
                rp_earth=fit.rp_earth,
                snr=signal.snr,
                sde=signal.sde,
                star_radius=star.radius,
                star_mass=star.mass,
                star_teff=star.teff,
                plots={
                    "raw_time": raw_t,
                    "raw_flux": raw_f,
                    "clean_time": clean_t,
                    "clean_flux": clean_f,
                    "fold_phase": fit.fold_phase,
                    "fold_flux": fit.fold_flux,
                    "model_phase": fit.model_phase,
                    "model_flux": fit.model_flux,
                },
                tests=tests,
                verdict=physics.verdict,
                confidence=final_confidence,
                cnn_global=cnn_global,
                explanation=template_explanation(
                    star_id=star_id,
                    period_days=fit.period,
                    depth_ppm=fit.depth_ppm,
                    duration_hours=fit.duration_hours,
                    rp_earth=fit.rp_earth,
                    snr=signal.snr,
                    verdict=physics.verdict,
                    confidence=final_confidence,
                    tests=tests,
                ),
            )
            result.candidates.append(candidate)
            emit(
                "candidate_found",
                star=star_id,
                planet=planet_number,
                period=round(fit.period, 4),
                depth_ppm=round(fit.depth_ppm),
                snr=round(signal.snr, 1),
                sde=round(signal.sde, 1),
                verdict=physics.verdict,
                confidence=final_confidence,
                cnn_global=cnn_global,
            )

            in_transit = transit_mask(
                time=time,
                period=signal.period,
                duration=2 * signal.duration,
                T0=signal.t0,
            )
            time, flux = time[~in_transit], flux[~in_transit]
            if len(time) < 1000:
                break

    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
        emit("error", star=star_id, message=result.error)

    emit("star_done", star=star_id, candidates=len(result.candidates))
    return result
