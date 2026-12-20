"""ESA WorldCover 2021 (10 m) land-cover shares per sub-basin."""
from __future__ import annotations

import math

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.warp import reproject

from .grid import Grid

WORLDCOVER = {
    10: "tree_cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built_up",
    60: "bare_sparse", 70: "snow_ice", 80: "water", 90: "herbaceous_wetland",
    95: "mangroves", 100: "moss_lichen",
}
FARMLAND = (30, 40)  # grassland (mostly improved pasture in the Suir) + cropland


def tile_names(lon_min: float, lat_min: float, lon_max: float, lat_max: float) -> list[str]:
    """WorldCover tiles are 3x3 degrees, named by their south-west corner."""
    names = []
    for lat in range(int(math.floor(lat_min / 3) * 3), int(math.floor(lat_max / 3) * 3) + 1, 3):
        for lon in range(int(math.floor(lon_min / 3) * 3), int(math.floor(lon_max / 3) * 3) + 1, 3):
            ns = f"N{lat:02d}" if lat >= 0 else f"S{-lat:02d}"
            ew = f"E{lon:03d}" if lon >= 0 else f"W{-lon:03d}"
            names.append(ns + ew)
    return names


def grid_lonlat_bounds(grid: Grid) -> tuple[float, float, float, float]:
    t = Transformer.from_crs(grid.crs, "EPSG:4326", always_xy=True)
    minx, miny, maxx, maxy = grid.bounds
    xs, ys = t.transform([minx, minx, maxx, maxx], [miny, maxy, miny, maxy])
    return min(xs), min(ys), max(xs), max(ys)


def load_worldcover(grid: Grid, url_template: str,
                    resampling: Resampling = Resampling.mode) -> np.ndarray:
    """Warp every needed tile onto the analysis grid (0 = no data)."""
    out = np.zeros(grid.shape, dtype="uint8")
    for tile in tile_names(*grid_lonlat_bounds(grid)):
        part = np.zeros(grid.shape, dtype="uint8")
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(url_template.format(tile=tile)) as src:
                reproject(rasterio.band(src, 1), part, dst_transform=grid.transform,
                          dst_crs=grid.crs, dst_nodata=0, resampling=resampling)
        out = np.where(part > 0, part, out)
    return out
