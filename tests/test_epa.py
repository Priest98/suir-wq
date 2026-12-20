import json
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from pyproj import Transformer

from suirwq import epa

FIX = Path(__file__).parent / "fixtures"


def test_wfs_url_filters_and_pages():
    url = epa.wfs_url("EPA:WFD_RiverSubBasins", "EU_CD", "IE_SE_16", start=40, count=20)
    q = parse_qs(urlparse(url).query)
    assert q["typeNames"] == ["EPA:WFD_RiverSubBasins"]
    assert q["startIndex"] == ["40"] and q["count"] == ["20"]
    assert q["sortBy"] == ["EU_CD"]  # stable order is required for paging
    assert unquote(url.split("CQL_FILTER=")[1]) == "EU_CD LIKE 'IE_SE_16%'"


def test_wfs_url_rejects_injection():
    with pytest.raises(ValueError):
        epa.wfs_url("EPA:X", "Code", "IE' OR 1=1 --")


def test_latest_status_uses_most_recent_period():
    wb = json.loads((FIX / "wfdapi_waterbody_IE_SE_16B020080.json").read_text())
    assert epa.latest_ecological_status(wb) == ("SW 2019-2024", "Good")


def test_trends_are_flattened():
    wb = json.loads((FIX / "wfdapi_waterbody_IE_SE_16B020080.json").read_text())
    trends = epa.nutrient_trends(wb)
    assert {t["ParameterName"] for t in trends} == {"Ammonia-Total (as N)",
                                                    "Total Oxidised Nitrogen (as N)"}
    assert all(set(t) == {"ParameterName", "StationName", "Status", "TrendDesc",
                          "DistanceToThreshold"} for t in trends)


def test_epa_coordinates_are_tm65_irish_grid():
    """The API gives both grid and lat/lon, which pins down the source CRS (EPSG:29902)."""
    wb = json.loads((FIX / "wfdapi_waterbody_IE_SE_16B020080.json").read_text())
    lon, lat = Transformer.from_crs("EPSG:29902", "EPSG:4326", always_xy=True).transform(
        wb["Easting"], wb["Northing"])
    assert lat == pytest.approx(wb["Latitude"], abs=2e-4)   # ~20 m
    assert lon == pytest.approx(wb["Longitude"], abs=3e-4)
