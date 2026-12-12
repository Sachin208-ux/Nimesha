"""Check: download a real Kepler light curve, clean it, and find the planet."""

import lightkurve as lk
import numpy as np
from astropy.timeseries import BoxLeastSquares
from wotan import flatten

print("Downloading Kepler-10 light curve (a known planet host)...")
lc = lk.search_lightcurve("Kepler-10", mission="Kepler", quarter=3).download()
lc = lc.remove_nans().normalize()

time = lc.time.value
flux = lc.flux.value
print(f"Points downloaded: {len(time)}")

print("Cleaning with wotan biweight...")
flat = flatten(time, flux, method="biweight", window_length=0.5)
mask = np.isfinite(flat)

print("Searching with BLS...")
bls = BoxLeastSquares(time[mask], flat[mask])
periods = np.linspace(0.5, 5, 20000)
result = bls.power(periods, 0.08)
best = periods[np.argmax(result.power)]

print(f"Best BLS period: {best:.3f} days")
print("Kepler-10b true period: about 0.837 days")
