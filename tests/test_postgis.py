"""Integration test against a real PostGIS. Run with:  DATABASE_URL=... pytest -m postgis"""
import os

import pytest

pytestmark = pytest.mark.postgis


@pytest.fixture(scope="module")
def engine():
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL not set")
    from sqlalchemy import create_engine

    from suirwq.config import load_settings
    from suirwq.db import load

    settings = load_settings()
    if not (settings.processed_dir / "suir_subbasins.gpkg").exists():
        pytest.skip("run `suirwq run` first")
    load(settings, url)
    return create_engine(url)


def test_loaded_and_valid(engine):
    from sqlalchemy import text
    with engine.connect() as con:
        n, invalid, srid = con.execute(text(
            "SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid(geometry)), "
            "max(ST_SRID(geometry)) FROM suir.subbasins")).one()
    assert n == 168 and invalid == 0 and srid == 2157


def test_views(engine):
    from sqlalchemy import text
    with engine.connect() as con:
        rows = con.execute(text("SELECT agri_pressure, n_waterbodies FROM suir.v_status_by_pressure")).all()
        assert sum(r.n_waterbodies for r in rows) == 168
        worst = con.execute(text("SELECT status FROM suir.v_priority_waterbodies LIMIT 1")).scalar()
        assert worst in {"Bad", "Poor"}


def test_field_observation_is_tagged_with_waterbody(engine):
    from sqlalchemy import text
    with engine.begin() as con:
        code, x, y = con.execute(text(
            "SELECT code, ST_X(p), ST_Y(p) FROM (SELECT code, ST_PointOnSurface(geometry) p "
            "FROM suir.subbasins ORDER BY code LIMIT 1) s")).one()
        tagged = con.execute(text(
            "INSERT INTO suir.field_observations (observer, obs_type, severity, ground_cover_pct, geom) "
            "VALUES ('test', 'bare_soil', 2, 30, ST_SetSRID(ST_MakePoint(:x, :y), 2157)) "
            "RETURNING waterbody_code"), {"x": x, "y": y}).scalar()
        assert tagged == code
        with pytest.raises(Exception):
            with con.begin_nested():
                con.execute(text(
                    "INSERT INTO suir.field_observations (observer, obs_type, severity, geom) "
                    "VALUES ('test', 'made_up', 9, ST_SetSRID(ST_MakePoint(:x, :y), 2157))"),
                    {"x": x, "y": y})
        con.execute(text("DELETE FROM suir.field_observations WHERE observer = 'test'"))
