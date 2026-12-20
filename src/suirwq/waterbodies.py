"""Assemble the analysis unit: one row per river waterbody sub-basin."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

from .config import Settings

BELOW_GOOD = {"Moderate", "Poor", "Bad"}


def read_epa(path: Path, crs: str) -> gpd.GeoDataFrame | pd.DataFrame:
    gdf = gpd.read_file(path)
    if gdf.geometry.isna().all():
        return pd.DataFrame(gdf.drop(columns="geometry"))
    return gdf.set_crs(crs, allow_override=True)


def build_subbasins(raw_dir: Path, settings: Settings) -> gpd.GeoDataFrame:
    """Join sub-basin polygons to latest WFD status and the agricultural-pressure flag."""
    sb = read_epa(raw_dir / "epa_subbasins.geojson", settings.source_crs)
    sb = sb.rename(columns={"EU_CD": "code", "NAME": "name", "AREAKM2": "area_km2"})
    sb = sb[["code", "name", "area_km2", "geometry"]].to_crs(settings.analysis_crs)

    st = read_epa(raw_dir / "epa_status.geojson", settings.source_crs)
    st = st.rename(columns={"European_Code": "code", "Status": "status",
                            "Period_for_WFD_Status": "status_period"})
    st = st[["code", "status", "status_period"]].drop_duplicates("code")

    pr = read_epa(raw_dir / "epa_pressures_agriculture.geojson", settings.source_crs)
    agri_codes = set(pr["Code"])

    out = sb.merge(st, on="code", how="left", validate="one_to_one")
    out["status_rank"] = out["status"].map(settings.status_order)
    out["below_good"] = out["status"].isin(BELOW_GOOD)
    out["agri_pressure"] = out["code"].isin(agri_codes)
    out["geometry"] = out.geometry.make_valid()
    return out.sort_values("code").reset_index(drop=True)
