"""Fast zonal statistics: rasterize polygon ids once, then aggregate with bincount."""
from __future__ import annotations

import numpy as np
from rasterio import features
from rasterio.transform import Affine


def zone_raster(geoms, transform: Affine, shape: tuple[int, int]) -> np.ndarray:
    """Burn zone index 1..n into a grid (0 = outside every zone)."""
    shapes = ((g, i + 1) for i, g in enumerate(geoms))
    return features.rasterize(shapes, out_shape=shape, transform=transform,
                              fill=0, dtype="int32", all_touched=False)


def zone_sum(zones: np.ndarray, values: np.ndarray, n: int) -> np.ndarray:
    """Sum of values per zone (length n, zone 1 is index 0)."""
    z = zones.ravel()
    v = np.asarray(values, dtype="float64").ravel()
    keep = (z > 0) & np.isfinite(v)
    return np.bincount(z[keep], weights=v[keep], minlength=n + 1)[1:]


def zone_count(zones: np.ndarray, mask: np.ndarray, n: int) -> np.ndarray:
    z = zones.ravel()
    m = np.asarray(mask, dtype=bool).ravel() & (z > 0)
    return np.bincount(z[m], minlength=n + 1)[1:]


def class_fractions(zones: np.ndarray, classes: np.ndarray, codes, n: int,
                    valid: np.ndarray | None = None) -> dict[int, np.ndarray]:
    """Share of each class code within each zone, among valid pixels."""
    valid = np.ones_like(zones, dtype=bool) if valid is None else valid
    total = zone_count(zones, valid, n).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {c: zone_count(zones, valid & (classes == c), n) / total for c in codes}


def zone_median(zones: np.ndarray, values: np.ndarray, n: int) -> np.ndarray:
    """Median of finite values per zone, via one sort."""
    z = zones.ravel()
    v = np.asarray(values, dtype="float64").ravel()
    keep = (z > 0) & np.isfinite(v)
    z, v = z[keep], v[keep]
    order = np.lexsort((v, z))
    z, v = z[order], v[order]
    out = np.full(n, np.nan)
    bounds = np.searchsorted(z, np.arange(1, n + 2))
    for i in range(n):
        a, b = bounds[i], bounds[i + 1]
        if b > a:
            out[i] = np.median(v[a:b])
    return out
