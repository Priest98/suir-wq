import json

import pytest
from fastapi.testclient import TestClient

import api.app as api_app

FEATURES = [
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-7.5, 52.5]},
     "properties": {"code": "IE_SE_16A", "status": "Good", "agri_pressure": False}},
    {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-7.6, 52.4]},
     "properties": {"code": "IE_SE_16B", "status": "Poor", "agri_pressure": True}},
]


@pytest.fixture
def client(tmp_path, monkeypatch):
    (tmp_path / "subbasins.geojson").write_text(json.dumps({"type": "FeatureCollection",
                                                            "features": FEATURES}))
    (tmp_path / "results.json").write_text(json.dumps({"summary": {"n_waterbodies": 2}}))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(api_app, "DATA", tmp_path)
    api_app._file_features.cache_clear()
    yield TestClient(api_app.app)
    api_app._file_features.cache_clear()


def test_health(client):
    assert client.get("/health").json() == {"ok": True, "backend": "file"}


def test_filters(client):
    assert len(client.get("/subbasins").json()["features"]) == 2
    poor = client.get("/subbasins", params={"status": "Poor"}).json()["features"]
    assert [f["properties"]["code"] for f in poor] == ["IE_SE_16B"]
    agri = client.get("/subbasins", params={"agri_pressure": "false"}).json()["features"]
    assert [f["properties"]["code"] for f in agri] == ["IE_SE_16A"]


def test_bad_status_and_missing_code(client):
    assert client.get("/subbasins", params={"status": "Terrible"}).status_code == 422
    assert client.get("/subbasins/NOPE").status_code == 404
    assert client.get("/subbasins/IE_SE_16B").json()["properties"]["status"] == "Poor"


def test_summary(client):
    assert client.get("/summary").json()["summary"]["n_waterbodies"] == 2
