"""Small read-only API over the sub-basin results.

Reads PostGIS when DATABASE_URL is set, otherwise the exported web/data GeoJSON,
so the map and API work the same with or without a database.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

DATA = Path(__file__).resolve().parents[1] / "web" / "data"
STATUSES = {"High", "Good", "Moderate", "Poor", "Bad"}

app = FastAPI(title="Suir water-quality monitor API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])


@lru_cache
def _file_features() -> list[dict]:
    return json.loads((DATA / "subbasins.geojson").read_text())["features"]


def _db_features(where: str = "", params: dict | None = None) -> list[dict]:
    from sqlalchemy import create_engine, text

    engine = create_engine(os.environ["DATABASE_URL"])
    sql = f"""
        SELECT json_build_object('type','Feature',
               'geometry', ST_AsGeoJSON(ST_Transform(ST_SimplifyPreserveTopology(geometry, 40), 4326), 5)::json,
               'properties', to_jsonb(s) - 'geometry')
        FROM suir.subbasins s {where} ORDER BY code"""
    with engine.connect() as con:
        return [r[0] for r in con.execute(text(sql), params or {})]


def features(status: str | None = None, agri_pressure: bool | None = None) -> list[dict]:
    if os.environ.get("DATABASE_URL"):
        clauses, params = [], {}
        if status:
            clauses.append("status = :status"); params["status"] = status
        if agri_pressure is not None:
            clauses.append("agri_pressure = :ap"); params["ap"] = agri_pressure
        return _db_features(("WHERE " + " AND ".join(clauses)) if clauses else "", params)
    out = _file_features()
    if status:
        out = [f for f in out if f["properties"]["status"] == status]
    if agri_pressure is not None:
        out = [f for f in out if f["properties"]["agri_pressure"] is agri_pressure]
    return out


@app.get("/health")
def health():
    return {"ok": True, "backend": "postgis" if os.environ.get("DATABASE_URL") else "file"}


@app.get("/subbasins")
def subbasins(status: str | None = Query(None), agri_pressure: bool | None = None):
    if status and status not in STATUSES:
        raise HTTPException(422, f"status must be one of {sorted(STATUSES)}")
    return {"type": "FeatureCollection", "features": features(status, agri_pressure)}


@app.get("/subbasins/{code}")
def subbasin(code: str):
    for f in features():
        if f["properties"]["code"] == code:
            return f
    raise HTTPException(404, "waterbody not found")


@app.get("/summary")
def summary():
    return json.loads((DATA / "results.json").read_text())
