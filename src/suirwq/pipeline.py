"""End-to-end run: EPA layers -> land cover -> Sentinel-2 -> indicators -> stats -> exports."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import rasterio

from . import analysis, export, landcover, sentinel
from .config import ROOT, Settings
from .grid import Grid
from .waterbodies import build_subbasins
from .zonal import zone_raster


def write_tif(path: Path, arr: np.ndarray, grid: Grid, nodata=None) -> None:
    profile = dict(driver="GTiff", height=grid.height, width=grid.width, count=1,
                   dtype=arr.dtype, crs=grid.crs, transform=grid.transform,
                   compress="deflate", tiled=True, nodata=nodata)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(arr, 1)


def run(settings: Settings, *, skip_sentinel: bool = False, web_dir: Path | None = None,
        log=print) -> dict:
    t0 = time.time()
    out_dir = settings.processed_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    log("1/5 Joining EPA sub-basins, WFD status and agricultural pressures")
    gdf = build_subbasins(settings.raw_dir, settings)
    n = len(gdf)

    log("2/5 Land cover (ESA WorldCover 2021) on a 20 m grid")
    g20 = Grid.covering(gdf.total_bounds, 20, settings.analysis_crs)
    lc20 = landcover.load_worldcover(g20, settings.worldcover_url, rasterio.enums.Resampling.nearest)
    z20 = zone_raster(gdf.geometry, g20.transform, g20.shape)
    gdf = gdf.join(analysis.landcover_indicators(z20, lc20, n))
    write_tif(out_dir / "worldcover_20m.tif", lc20, g20, nodata=0)

    if not skip_sentinel:
        res = settings.s2_resolution_m
        log(f"3/5 Sentinel-2 L2A on a {res} m grid")
        g = Grid.covering(gdf.total_bounds, res, settings.analysis_crs)
        lc = landcover.load_worldcover(g, settings.worldcover_url)  # majority class per cell
        z = zone_raster(gdf.geometry, g.transform, g.shape)
        bbox = landcover.grid_lonlat_bounds(g)
        seasons = {}
        for season, window in (("winter", settings.winter_window), ("summer", settings.summer_window)):
            items = sentinel.search_items(g, bbox, window, settings.stac_url,
                                          settings.s2_collection, settings.max_cloud_pct)
            log(f"  {season} {window}: {len(items)} scenes")
            seasons[season] = sentinel.accumulate_season(g, items, settings.bare_ndvi_threshold, log)
        bare = seasons["winter"].bare_frequency()
        ndvi_mean = seasons["summer"].mean_ndvi()
        gdf["winter_bare_pct"] = 100 * analysis.farmland_mean(z, bare, lc, n)
        gdf["summer_ndvi"] = analysis.farmland_mean(z, ndvi_mean, lc, n)
        write_tif(out_dir / "winter_bare_frequency.tif", bare.astype("float32"), g, nodata=np.nan)
        write_tif(out_dir / "summer_mean_ndvi.tif", ndvi_mean.astype("float32"), g, nodata=np.nan)
        s2_meta = {s: {"window": w, "solar_days": st.n_scenes,
                       "boa_offset_applied": st.offsets_used[0],
                       "median_clear_obs_on_farmland": float(np.median(
                           st.n_clear[np.isin(lc, landcover.FARMLAND) & (z > 0)]))}
                   for (s, w), st in zip((("winter", settings.winter_window),
                                          ("summer", settings.summer_window)), seasons.values())}
    else:
        log("3/5 Sentinel-2 skipped")
        s2_meta = None

    log("4/5 Statistics")
    results = {
        "study_area": "River Suir catchment (WFD catchment 16)",
        "summary": analysis.summarise(gdf),
        "agri_pressure_vs_status": analysis.pressure_contingency(gdf),
        "indicators_vs_status": analysis.spearman_table(gdf).to_dict(orient="records"),
        "sentinel2": s2_meta,
        "runtime_s": round(time.time() - t0, 1),
    }

    log("5/5 Exports")
    gdf.drop(columns="geometry").to_csv(out_dir / "subbasin_indicators.csv", index=False)
    export.to_geopackage(gdf, out_dir / "suir_subbasins.gpkg")
    (out_dir / "results.json").write_text(json.dumps(results, indent=2, default=float))
    web_dir = web_dir or ROOT / "web" / "data"
    web_dir.mkdir(parents=True, exist_ok=True)
    export.to_web_geojson(gdf, web_dir / "subbasins.geojson")
    (web_dir / "results.json").write_text(json.dumps(results, default=float))
    return results
