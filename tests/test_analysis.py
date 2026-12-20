import numpy as np
import pandas as pd
import pytest

from suirwq.analysis import pressure_contingency, spearman_table, summarise


@pytest.fixture
def table():
    rng = np.random.default_rng(7)
    n = 120
    bare = rng.uniform(0, 30, n)
    rank = np.clip(np.round(4.5 - bare / 10 + rng.normal(0, 0.5, n)), 1, 5).astype(int)
    status = pd.Series(rank).map({5: "High", 4: "Good", 3: "Moderate", 2: "Poor", 1: "Bad"})
    return pd.DataFrame({"status": status, "status_rank": rank, "below_good": rank < 4,
                         "winter_bare_pct": bare, "pct_farmland": rng.uniform(40, 95, n),
                         "agri_pressure": rank < 4, "area_km2": np.full(n, 10.0)})


def test_spearman_detects_planted_relationship(table):
    t = spearman_table(table).set_index("indicator")
    assert t.loc["winter_bare_pct", "spearman_rho"] < -0.5
    assert t.loc["winter_bare_pct", "spearman_p"] < 1e-6
    assert abs(t.loc["pct_farmland", "spearman_rho"]) < 0.3   # pure noise column
    assert t.loc["winter_bare_pct", "median_below_good"] > t.loc["winter_bare_pct", "median_good_or_better"]


def test_pressure_contingency_counts(table):
    r = pressure_contingency(table)
    assert r["pct_below_good_with_agri_pressure"] == 100.0
    assert r["pct_below_good_without_agri_pressure"] == 0.0
    assert sum(r["table"]["agri_pressure"]) + sum(r["table"]["no_agri_pressure"]) == len(table)


def test_summary_area_share(table):
    s = summarise(table)
    assert s["n_waterbodies"] == 120
    assert s["pct_area_below_good"] == pytest.approx(s["pct_below_good"])  # equal areas
