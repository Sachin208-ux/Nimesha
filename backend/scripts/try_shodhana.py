from app.core.logging import setup_logging
from clients.mast import fetch_light_curve
from pipeline.shodhana.clean import clean


if __name__ == "__main__":
    setup_logging()
    df = fetch_light_curve("Kepler-10", "Kepler")
    result = clean(df["time"].to_numpy(), df["flux"].to_numpy())

    raw_ppm = result.flux.std() * 1e6
    clean_ppm = result.flat.std() * 1e6
    print(f"Points kept:      {len(result.time)}")
    print(f"Outliers clipped: {result.n_clipped}")
    print(f"Scatter before:   {raw_ppm:.0f} ppm")
    print(f"Scatter after:    {clean_ppm:.0f} ppm")
