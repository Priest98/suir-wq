"""Sentinel-2 L2A indicators on farmland: winter bare-soil frequency and summer NDVI.

Bare soil over winter is the main window for nutrient and sediment loss from tillage land,
so the share of clear winter observations in which a farmland pixel is bare (NDVI below a
threshold) is used as an exposure indicator.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from .grid import Grid

# Scene Classification Layer codes that are clear land observations
SCL_VEGETATION, SCL_NOT_VEGETATED = 4, 5
CLEAR_LAND = (SCL_VEGETATION, SCL_NOT_VEGETATED)


def reflectance(dn: np.ndarray, scale: float = 1e-4, offset: float = 0.0) -> np.ndarray:
    r = dn.astype("float32") * scale + offset
    r[dn == 0] = np.nan  # 0 is L2A no-data
    return r


def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        out = (nir - red) / (nir + red)
    out[~np.isfinite(out)] = np.nan
    return np.clip(out, -1, 1)


def clear_land(scl: np.ndarray) -> np.ndarray:
    return np.isin(scl, CLEAR_LAND)


@dataclass
class SeasonStack:
    """Streaming per-pixel accumulators, so a season never sits in memory at once."""
    shape: tuple[int, int]
    bare_threshold: float = 0.25
    n_clear: np.ndarray = field(init=False)
    n_bare: np.ndarray = field(init=False)
    ndvi_sum: np.ndarray = field(init=False)
    n_scenes: int = 0
    offsets_used: list = field(default_factory=list)

    def __post_init__(self):
        self.n_clear = np.zeros(self.shape, "uint16")
        self.n_bare = np.zeros(self.shape, "uint16")
        self.ndvi_sum = np.zeros(self.shape, "float32")

    def add(self, red_refl: np.ndarray, nir_refl: np.ndarray, scl: np.ndarray) -> None:
        v = ndvi(red_refl, nir_refl)
        ok = clear_land(scl) & np.isfinite(v)
        self.n_clear += ok
        self.n_bare += ok & (v < self.bare_threshold)
        self.ndvi_sum += np.where(ok, v, 0).astype("float32")
        self.n_scenes += 1

    def bare_frequency(self, min_obs: int = 3) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            f = self.n_bare / self.n_clear
        f[self.n_clear < min_obs] = np.nan
        return f

    def mean_ndvi(self, min_obs: int = 3) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            m = self.ndvi_sum / self.n_clear
        m[self.n_clear < min_obs] = np.nan
        return m


def _scale_offset(item, band: str) -> tuple[float, float]:
    bands = item.assets[band].extra_fields.get("raster:bands") or [{}]
    return float(bands[0].get("scale", 1e-4)), float(bands[0].get("offset", 0.0))


def effective_offset(red_dn: np.ndarray, scl: np.ndarray, scale: float, offset: float) -> float:
    """Guard against applying the BOA offset twice.

    Catalogue metadata can advertise offset -0.1 (processing baseline >= 04.00) for files whose
    values were already harmonised. If the median red DN over vegetation is below the offset
    itself, applying it would give negative reflectance for most green pixels, which is
    physically impossible, so the offset has already been removed.
    """
    if offset >= 0:
        return offset
    veg = red_dn[(scl == SCL_VEGETATION) & (red_dn > 0)]
    if veg.size and np.median(veg) < -offset / scale:
        return 0.0
    return offset


def search_items(grid: Grid, lonlat_bbox, window: str, stac_url: str, collection: str,
                 max_cloud: int):
    from pystac_client import Client

    client = Client.open(stac_url)
    search = client.search(collections=[collection], bbox=lonlat_bbox, datetime=window,
                           query={"eo:cloud_cover": {"lt": max_cloud}})
    return list(search.items())


def group_by_day(items) -> dict[str, list]:
    days = defaultdict(list)
    for it in items:
        days[it.datetime.strftime("%Y-%m-%d")].append(it)
    return dict(sorted(days.items()))


def accumulate_season(grid: Grid, items, bare_threshold: float, log=print) -> SeasonStack:
    """Load one solar day at a time onto the analysis grid and update the accumulators."""
    import odc.stac
    from odc.geo.geobox import GeoBox

    geobox = GeoBox(grid.shape, grid.transform, grid.crs)
    stack = SeasonStack(grid.shape, bare_threshold)
    days = group_by_day(items)

    def load(its):
        return odc.stac.load(its, bands=["red", "nir", "scl"], geobox=geobox,
                             groupby="solar_day", resampling={"scl": "nearest", "*": "average"},
                             fail_on_error=False)

    # Decide the offset once per season from the clearest day; hazy days misclassified as
    # vegetation would otherwise flip the decision scene by scene.
    clearest = min(days.values(), key=lambda its: np.mean([i.properties["eo:cloud_cover"] for i in its]))
    scale, meta_offset = _scale_offset(clearest[0], "red")
    probe = load(clearest)
    offset = effective_offset(probe["red"].isel(time=0).values, probe["scl"].isel(time=0).values,
                              scale, meta_offset)
    stack.offsets_used.append(offset)
    log(f"  offset from clearest day {clearest[0].datetime:%Y-%m-%d}: {offset:+.1f} "
        f"(catalogue says {meta_offset:+.1f})")

    for day, its in days.items():
        ds = probe if its is clearest else load(its)
        for t in range(ds.sizes["time"]):
            red = reflectance(ds["red"].isel(time=t).values, scale, offset)
            nir = reflectance(ds["nir"].isel(time=t).values, scale, offset)
            stack.add(red, nir, ds["scl"].isel(time=t).values)
        log(f"  {day}: {len(its)} tile(s), clear-pixel total {int(stack.n_clear.sum()):,}")
    return stack
