"""Clean -> search -> star lookup -> physical fit, on the demo stars."""

from app.core.logging import setup_logging
from clients.catalog import get_star_params
from clients.mast import fetch_light_curve
from pipeline.anveshana.search import search
from pipeline.fitting.transit_fit import fit_transit
from pipeline.shodhana.clean import clean, window_for_duration

# (star, mission, published planet radius in Earth radii, for comparison)
DEMO = [
    ("Kepler-10", "Kepler", 1.47),
    ("K2-236", "K2", 6.1),
    ("TOI-4603", "TESS", 11.4),
]


if __name__ == "__main__":
    setup_logging()
    for star, mission, published_rp in DEMO:
        df = fetch_light_curve(star, mission)
        t, f = df["time"].to_numpy(), df["flux"].to_numpy()

        first_pass = clean(t, f)
        first = search(first_pass.time, first_pass.flat)
        cleaned = clean(
            t,
            f,
            window_days=window_for_duration(first.duration),
            ephemeris=(first.period, first.t0, first.duration),
        )
        sig = search(cleaned.time, cleaned.flat)

        starp = get_star_params(star)
        fit = fit_transit(
            cleaned.time,
            cleaned.flat,
            sig.period,
            sig.t0,
            sig.duration,
            sig.depth,
            star_radius=starp.radius,
            star_mass=starp.mass,
        )
        rp_text = f"{fit.rp_earth:5.2f}" if fit.rp_earth else "  n/a"
        star_r = starp.radius if starp.radius else float("nan")
        print(
            f"{star:<10} P={fit.period:7.3f} d | "
            f"depth={fit.depth_ppm:6.0f} ppm | "
            f"dur={fit.duration_hours:4.1f} h | "
            f"R*={star_r:.2f} Rsun | "
            f"Rp={rp_text} Re (published ~{published_rp}) | "
            f"fit_ok={fit.success}"
        )
