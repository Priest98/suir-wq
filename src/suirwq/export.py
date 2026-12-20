"""Write analysis outputs: GeoPackage for GIS, light GeoJSON for the web map."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np

WEB_COLUMNS = ["code", "name", "area_km2", "status", "status_rank", "below_good",
               "agri_pressure", "pct_farmland", "pct_cropland", "pct_tree_cover",
               "pct_built_up", "winter_bare_pct", "summer_ndvi"]


def to_web_geojson(gdf: gpd.GeoDataFrame, path: Path, tolerance_m: float = 40.0,
                   decimals: int = 5) -> Path:
    """Simplify in metres, reproject to WGS84 and round, to keep the file small."""
    web = gdf[[c for c in WEB_COLUMNS if c in gdf] + ["geometry"]].copy()
    web["geometry"] = web.geometry.simplify(tolerance_m, preserve_topology=True)
    web = web.to_crs("EPSG:4326")
    for c in web.select_dtypes("float").columns:
        web[c] = web[c].round(2)
    fc = json.loads(web.to_json(drop_id=True))

    def rnd(coords):
        if isinstance(coords[0], (int, float)):
            return [round(coords[0], decimals), round(coords[1], decimals)]
        return [rnd(c) for c in coords]

    for f in fc["features"]:
        f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
        f["properties"] = {k: (None if isinstance(v, float) and np.isnan(v) else v)
                           for k, v in f["properties"].items()}
    path.write_text(json.dumps(fc, separators=(",", ":")))
    return path


def to_geopackage(gdf: gpd.GeoDataFrame, path: Path) -> Path:
    gdf.to_file(path, layer="subbasins", driver="GPKG")
    return path
