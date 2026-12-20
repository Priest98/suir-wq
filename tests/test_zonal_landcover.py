import numpy as np
import pytest
from shapely.geometry import box

from suirwq.analysis import farmland_mean, landcover_indicators
from suirwq.grid import Grid
from suirwq.landcover import tile_names
from suirwq.zonal import class_fractions, zone_median, zone_raster, zone_sum


@pytest.fixture
def two_zones():
    g = Grid.covering((0, 0, 100, 50), 10, "EPSG:2157")  # 10 x 5 cells
    zones = zone_raster([box(0, 0, 50, 50), box(50, 0, 100, 50)], g.transform, g.shape)
    return g, zones


def test_grid_snaps_outward():
    g = Grid.covering((3, 7, 98, 41), 10, "EPSG:2157")
    assert g.bounds == (0, 0, 100, 50)
    assert g.shape == (5, 10)


def test_zone_raster_covers_each_half(two_zones):
    _, zones = two_zones
    assert (zones[:, :5] == 1).all() and (zones[:, 5:] == 2).all()


def test_class_fractions_and_indicators(two_zones):
    _, zones = two_zones
    lc = np.full(zones.shape, 30, "uint8")      # grassland everywhere
    lc[:, 5:8] = 40                             # cropland in zone 2: 3 of 5 columns
    lc[:, 9] = 10                               # trees in last column
    lc[0, 0] = 0                                # one no-data cell in zone 1
    f = class_fractions(zones, lc, (30, 40), 2, valid=lc > 0)
    assert f[30][0] == pytest.approx(1.0)       # no-data excluded from the denominator
    assert f[40][1] == pytest.approx(0.6)
    ind = landcover_indicators(zones, lc, 2)
    assert ind.loc[1, "pct_farmland"] == pytest.approx(80.0)
    assert ind.loc[1, "pct_tree_cover"] == pytest.approx(20.0)


def test_farmland_mean_ignores_other_classes_and_nan(two_zones):
    _, zones = two_zones
    lc = np.full(zones.shape, 30, "uint8")
    lc[:, 0] = 10                               # forest column in zone 1, value 1.0 ignored
    vals = np.full(zones.shape, 0.2)
    vals[:, 0] = 1.0
    vals[0, 1] = np.nan
    m = farmland_mean(zones, vals, lc, 2)
    assert m == pytest.approx([0.2, 0.2])


def test_zone_sum_and_median(two_zones):
    _, zones = two_zones
    vals = np.arange(zones.size, dtype=float).reshape(zones.shape)
    assert zone_sum(zones, vals, 2).sum() == pytest.approx(vals.sum())
    med = zone_median(zones, vals, 2)
    assert med[0] == pytest.approx(np.median(vals[:, :5]))
    assert med[1] == pytest.approx(np.median(vals[:, 5:]))


def test_worldcover_tiles_for_the_suir():
    # Suir catchment spans roughly 6.9-8.2 W, 52.1-52.9 N: all inside the 9W-6W tile
    assert tile_names(-8.2, 52.1, -6.9, 52.9) == ["N51W009"]
    # an extent crossing 6 W needs the neighbouring tile too
    assert sorted(tile_names(-6.5, 53.9, -5.5, 54.2)) == [
        "N51W006", "N51W009", "N54W006", "N54W009"]
