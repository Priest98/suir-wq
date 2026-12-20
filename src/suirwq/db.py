"""Load processed sub-basins into PostGIS and create the reporting views."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd

from .config import ROOT, Settings


def load(settings: Settings, url: str) -> None:
    from sqlalchemy import create_engine, text

    engine = create_engine(url)
    gdf = gpd.read_file(settings.processed_dir / "suir_subbasins.gpkg", layer="subbasins")
    with engine.begin() as con:
        con.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        con.execute(text("CREATE SCHEMA IF NOT EXISTS suir"))
        # release dependants so a re-run can replace the table; schema.sql restores them
        con.execute(text("DROP VIEW IF EXISTS suir.v_priority_waterbodies, suir.v_status_by_pressure"))
        con.execute(text("ALTER TABLE IF EXISTS suir.field_observations "
                         "DROP CONSTRAINT IF EXISTS field_obs_waterbody_fk"))
    gdf.to_postgis("subbasins", engine, schema="suir", if_exists="replace", index=False)
    sql = (ROOT / "sql" / "schema.sql").read_text()
    with engine.begin() as con:
        con.exec_driver_sql(sql)
    print(f"loaded {len(gdf)} sub-basins into suir.subbasins")
