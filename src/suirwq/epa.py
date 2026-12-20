"""Clients for EPA Ireland open water data.

Two services are used:

* EPA GeoServer WFS (https://gis.epa.ie/geoserver/EPA/ows): river sub-basin polygons,
  latest WFD ecological status, and significant-pressure flags. Geometry is TM65 Irish Grid
  (EPSG:29902).
* WFD Open Data API (https://wfdapi.edenireland.ie/api): per-waterbody status history,
  pressures and nutrient trends.

Both are published under CC BY 4.0 by the Environmental Protection Agency.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from urllib.parse import quote, urlencode

import requests

WFS_URL = "https://gis.epa.ie/geoserver/EPA/ows"
WFD_API = "https://wfdapi.edenireland.ie/api"

# layer name -> (code attribute used for filtering, attributes to keep or None for all)
LAYERS = {
    "subbasins": ("EPA:WFD_RiverSubBasins", "EU_CD", None),
    "status": (
        "EPA:RWB_WFD_LatestStatus",
        "European_Code",
        ["European_Code", "Name", "Status", "Period_for_WFD_Status"],
    ),
    "pressures_agriculture": (
        "EPA:WFD_RWB_Pressures_Agriculture",
        "Code",
        ["Code", "Name", "PressureCategory"],
    ),
}


def wfs_url(type_name: str, code_attr: str, prefix: str, *, properties=None,
            start: int = 0, count: int = 20) -> str:
    """Build a paged WFS 2.0 GetFeature URL filtered to waterbodies whose code starts with prefix."""
    if not prefix.replace("_", "").isalnum():
        raise ValueError(f"unsafe waterbody prefix: {prefix!r}")
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": type_name,
        "outputFormat": "application/json",
        "sortBy": code_attr,
        "count": count,
        "startIndex": start,
    }
    if properties:
        params["propertyName"] = ",".join(properties)
    cql = f"{code_attr} LIKE '{prefix}%'"
    return f"{WFS_URL}?{urlencode(params)}&CQL_FILTER={quote(cql)}"


def fetch_layer(name: str, prefix: str, *, page_size: int = 20, session=None,
                pause: float = 0.5) -> dict:
    """Download every feature of a layer for one catchment, following WFS paging."""
    type_name, code_attr, props = LAYERS[name]
    s = session or requests.Session()
    features, start, crs = [], 0, None
    while True:
        r = s.get(wfs_url(type_name, code_attr, prefix, properties=props,
                          start=start, count=page_size), timeout=120)
        r.raise_for_status()
        fc = r.json()
        crs = crs or fc.get("crs")
        batch = fc.get("features", [])
        features.extend(batch)
        matched = fc.get("numberMatched")
        start += len(batch)
        if not batch or (isinstance(matched, int) and start >= matched):
            break
        time.sleep(pause)
    return {"type": "FeatureCollection", "crs": crs, "features": features}


def fetch_all(prefix: str, raw_dir: Path) -> dict[str, Path]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    out = {}
    for name in LAYERS:
        path = raw_dir / f"epa_{name}.geojson"
        path.write_text(json.dumps(fetch_layer(name, prefix)))
        out[name] = path
    return out


# ---------------------------------------------------------------- WFD Open Data API

def get_json(path: str, session=None) -> dict:
    s = session or requests.Session()
    r = s.get(f"{WFD_API}/{path.lstrip('/')}", timeout=60)
    r.raise_for_status()
    return r.json()


def get_catchment(code: str, session=None) -> dict:
    return get_json(f"catchment/{code}", session)


def get_waterbody(code: str, session=None) -> dict:
    return get_json(f"waterbody/{code}", session)


def latest_ecological_status(waterbody: dict) -> tuple[str | None, str | None]:
    """Return (period, ecological status) for the most recent monitoring period."""
    periods = waterbody.get("Status") or []
    if not periods:
        return None, None
    latest = max(periods, key=lambda p: p.get("Code", ""))
    for item in latest.get("Status", []):
        if item.get("Name") == "Ecological Status or Potential":
            return latest.get("Code"), item.get("Status")
    return latest.get("Code"), None


def nutrient_trends(waterbody: dict) -> list[dict]:
    """Flatten the Trends block (nitrogen, phosphate, ammonia direction at each station)."""
    keep = ("ParameterName", "StationName", "Status", "TrendDesc", "DistanceToThreshold")
    return [{k: t.get(k) for k in keep} for t in waterbody.get("Trends") or []]
