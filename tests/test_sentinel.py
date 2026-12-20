import numpy as np
import pytest

from suirwq.sentinel import SeasonStack, clear_land, effective_offset, ndvi, reflectance


def test_reflectance_applies_boa_offset_and_nodata():
    dn = np.array([0, 1000, 3000], dtype="uint16")
    r = reflectance(dn, 1e-4, -0.1)        # processing baseline >= 04.00
    assert np.isnan(r[0])
    assert r[1:] == pytest.approx([0.0, 0.2], abs=1e-6)


def test_effective_offset_detects_already_harmonised_data():
    scl = np.full(100, 4)
    # real July 2026 Suir scene: vegetation red DN ~509, i.e. offset already removed
    harmonised = np.full(100, 509, dtype="uint16")
    raw = harmonised + 1000                     # same surface with the +1000 DN offset still in
    assert effective_offset(harmonised, scl, 1e-4, -0.1) == 0.0
    assert effective_offset(raw, scl, 1e-4, -0.1) == -0.1
    assert effective_offset(raw, scl, 1e-4, 0.0) == 0.0
    # both paths give the same NDVI for the same surface
    nir_h = np.full(100, 4080, dtype="uint16")
    v_h = ndvi(reflectance(harmonised, 1e-4, 0.0), reflectance(nir_h, 1e-4, 0.0))
    v_r = ndvi(reflectance(raw, 1e-4, -0.1), reflectance(nir_h + 1000, 1e-4, -0.1))
    assert v_h == pytest.approx(v_r) and v_h[0] == pytest.approx(0.7781, abs=1e-3)


def test_ndvi_values():
    red = np.array([0.05, 0.2, 0.0])
    nir = np.array([0.45, 0.2, 0.0])
    v = ndvi(red, nir)
    assert v[0] == pytest.approx(0.8) and v[1] == pytest.approx(0.0)
    assert np.isnan(v[2])


def test_clear_land_excludes_cloud_shadow_water():
    scl = np.array([3, 4, 5, 6, 8, 9, 10])
    assert clear_land(scl).tolist() == [False, True, True, False, False, False, False]


def test_season_stack_bare_frequency():
    s = SeasonStack((1, 3), bare_threshold=0.25)
    red_bare, nir_bare = np.full((1, 3), 0.15), np.full((1, 3), 0.20)   # NDVI 0.14
    red_veg, nir_veg = np.full((1, 3), 0.04), np.full((1, 3), 0.40)     # NDVI 0.82
    land, cloud = np.full((1, 3), 4), np.full((1, 3), 9)
    # pixel 0: bare 2 of 4 clear; pixel 1: always vegetated; pixel 2: only clouds
    for red, nir, scl in [(red_bare, nir_bare, land), (red_bare, nir_bare, land),
                          (red_veg, nir_veg, land), (red_veg, nir_veg, land)]:
        scl = scl.copy(); scl[0, 2] = 9
        if red is red_veg:
            red = red.copy(); nir = nir.copy()
        s.add(red, nir, scl)
    s.add(red_bare, nir_bare, cloud)                                   # fully cloudy day
    s.n_bare[0, 1] = 0                                                  # pixel 1 never bare
    f = s.bare_frequency(min_obs=3)
    assert f[0, 0] == pytest.approx(0.5)
    assert np.isnan(f[0, 2])                                            # too few clear obs
    assert s.n_scenes == 5
    assert s.mean_ndvi()[0, 0] == pytest.approx((2 * 0.142857 + 2 * 0.818182) / 4, rel=1e-3)
