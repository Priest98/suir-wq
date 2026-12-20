from pathlib import Path

from suirwq.config import Settings
from suirwq.waterbodies import build_subbasins

FIX = Path(__file__).parent / "fixtures"


def test_join_real_epa_sample():
    gdf = build_subbasins(FIX, Settings())
    assert len(gdf) == 6
    assert gdf["code"].is_unique
    assert gdf.crs.to_epsg() == 2157
    assert gdf["status"].notna().all()
    assert set(gdf["status"]) <= {"High", "Good", "Moderate", "Poor", "Bad"}
    # below_good must agree with the ordinal rank (Good = 4)
    assert (gdf["below_good"] == (gdf["status_rank"] < 4)).all()
    assert gdf["agri_pressure"].sum() == 1
    # EPA area attribute vs computed polygon area (km2) within 1 %
    ratio = gdf.geometry.area / 1e6 / gdf["area_km2"]
    assert ratio.between(0.99, 1.01).all()
    assert gdf.geometry.is_valid.all()
