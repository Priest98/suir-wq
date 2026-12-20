"""Project settings loaded from config.yaml."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    catchment_code: str = "16"
    waterbody_prefix: str = "IE_SE_16"
    source_crs: str = "EPSG:29902"
    analysis_crs: str = "EPSG:2157"
    stac_url: str = "https://earth-search.aws.element84.com/v1"
    s2_collection: str = "sentinel-2-l2a"
    s2_resolution_m: int = 40
    winter_window: str = "2025-11-01/2026-02-28"
    summer_window: str = "2026-05-01/2026-08-31"
    max_cloud_pct: int = 60
    bare_ndvi_threshold: float = 0.25
    worldcover_url: str = (
        "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
        "ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
    )
    status_order: dict = field(
        default_factory=lambda: {"High": 5, "Good": 4, "Moderate": 3, "Poor": 2, "Bad": 1}
    )
    data_dir: Path = ROOT / "data"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def processed_dir(self) -> Path:
        return self.data_dir / "processed"


def load_settings(path: str | Path | None = None) -> Settings:
    path = Path(path) if path else ROOT / "config.yaml"
    if not path.exists():
        return Settings()
    values = yaml.safe_load(path.read_text()) or {}
    known = {k: v for k, v in values.items() if k in Settings.__dataclass_fields__}
    return Settings(**known)
