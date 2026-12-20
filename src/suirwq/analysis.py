"""Indicator table and the statistical tests linking land use to WFD status."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .landcover import FARMLAND
from .zonal import class_fractions, zone_count, zone_sum

INDICATORS = {
    "pct_farmland": "Farmland share (grassland + cropland), %",
    "pct_cropland": "Cropland share, %",
    "pct_tree_cover": "Tree cover share, %",
    "pct_built_up": "Built-up share, %",
    "winter_bare_pct": "Winter bare-soil frequency on farmland, %",
    "summer_ndvi": "Mean summer NDVI on farmland",
}


def landcover_indicators(zones: np.ndarray, lc: np.ndarray, n: int) -> pd.DataFrame:
    f = class_fractions(zones, lc, (10, 30, 40, 50), n, valid=lc > 0)
    return pd.DataFrame({
        "pct_farmland": 100 * (f[30] + f[40]),
        "pct_cropland": 100 * f[40],
        "pct_tree_cover": 100 * f[10],
        "pct_built_up": 100 * f[50],
    })


def farmland_mean(zones: np.ndarray, values: np.ndarray, lc: np.ndarray, n: int) -> np.ndarray:
    m = np.isin(lc, FARMLAND) & np.isfinite(values)
    with np.errstate(invalid="ignore", divide="ignore"):
        return zone_sum(zones, np.where(m, values, np.nan), n) / zone_count(zones, m, n)


def spearman_table(df: pd.DataFrame, target: str = "status_rank") -> pd.DataFrame:
    rows = []
    for col, label in INDICATORS.items():
        if col not in df:
            continue
        d = df[[col, target]].dropna()
        rho, p = stats.spearmanr(d[col], d[target])
        good = df.loc[~df["below_good"], col].dropna()
        bad = df.loc[df["below_good"], col].dropna()
        u_p = stats.mannwhitneyu(bad, good, alternative="two-sided").pvalue if len(good) and len(bad) else np.nan
        rows.append({"indicator": col, "label": label, "n": len(d), "spearman_rho": rho,
                     "spearman_p": p, "median_below_good": bad.median(),
                     "median_good_or_better": good.median(), "mannwhitney_p": u_p})
    return pd.DataFrame(rows)


def pressure_contingency(df: pd.DataFrame) -> dict:
    table = pd.crosstab(df["agri_pressure"], df["below_good"]).reindex(
        index=[False, True], columns=[False, True], fill_value=0)
    odds, p = stats.fisher_exact(table.values)
    pct = df.groupby("agri_pressure")["below_good"].mean().reindex([False, True]) * 100
    return {
        "table": {"no_agri_pressure": table.loc[False].tolist(),
                  "agri_pressure": table.loc[True].tolist(),
                  "columns": ["good_or_better", "below_good"]},
        "pct_below_good_with_agri_pressure": float(pct.loc[True]),
        "pct_below_good_without_agri_pressure": float(pct.loc[False]),
        "odds_ratio": float(odds),
        "fisher_p": float(p),
    }


def summarise(df: pd.DataFrame) -> dict:
    status_counts = df["status"].value_counts().to_dict()
    area = df.groupby("below_good")["area_km2"].sum()
    return {
        "n_waterbodies": int(len(df)),
        "catchment_area_km2": float(df["area_km2"].sum()),
        "status_counts": {k: int(v) for k, v in status_counts.items()},
        "pct_below_good": float(100 * df["below_good"].mean()),
        "pct_area_below_good": float(100 * area.get(True, 0) / area.sum()),
        "n_agri_pressure": int(df["agri_pressure"].sum()),
    }
