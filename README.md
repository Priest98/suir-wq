# River Suir water-quality monitor

**Which land uses go with poor river status in the Suir catchment?** This pipeline joins EPA
Water Framework Directive (WFD) status for all 168 river waterbodies in the Suir (catchment 16:
Tipperary, Kilkenny and Waterford) to the land that drains into each one. It measures land cover
from ESA WorldCover and winter bare soil from Sentinel-2, then tests which measures separate
waterbodies below "Good" status from those that meet it.

**Live map:** https://priest98.github.io/suir-wq/ &nbsp;·&nbsp; **API:** `uvicorn api.app:app`

![WFD status by river sub-basin](docs/map_status.png)

## Findings (WFD status 2019–2024, imagery Nov 2025 – Aug 2026)

| | |
|---|---|
| River waterbodies | 168 (3,553 km²) |
| Below Good status | 116 (69 %): 72 Moderate, 44 Poor. That is 68 % of the catchment by area |
| At Good or High | 52: 48 Good, 4 High |

Each value is a median across sub-basins. ρ is the Spearman correlation with status rank (Bad 1 … High 5), n = 168.

| Indicator | Below Good | Good or better | ρ | p |
|---|---:|---:|---:|---:|
| Cropland share | 4.8 % | 0.9 % | −0.32 | < 0.001 |
| Built-up share | 0.9 % | 0.6 % | −0.34 | < 0.001 |
| Tree cover share | 13.4 % | 22.4 % | +0.33 | < 0.001 |
| Farmland share (grass + crop) | 84.4 % | 76.7 % | −0.24 | 0.002 |
| Winter bare soil on farmland | 0.12 % | 0.18 % | +0.02 | 0.83 |
| Mean summer NDVI on farmland | 0.74 | 0.74 | +0.14 | 0.07 |

- **Cropland, built-up land and lack of tree cover track poor status.** Sub-basins below Good
  have about five times the median cropland share of those at Good or better. The tillage belt
  between Cashel, Cahir and Clonmel stands out (see `docs/map_cropland.png`).
- **Winter bare soil does not explain status here.** On this mostly grassland catchment, a
  median farmland pixel was bare in almost none of its clear winter observations. The indicator
  has too little spread to separate waterbodies. That is a negative result, and it is reported
  as one.
- **The EPA agricultural-pressure flag is not used as evidence.** 68 of the 69 flagged
  waterbodies are below Good, but EPA assigns significant pressures mainly to waterbodies that
  are already failing, so this agreement is circular by design.

**Limits.** These are associations, not causes. Lowland sub-basins on the main channel tend to
have more cropland and towns at the same time, so the indicators are confounded with position in
the network. Neighbouring sub-basins are not independent, so p-values are optimistic. WorldCover's
"cropland" class includes some grass in rotation.

## Data

| Source | What | Licence |
|---|---|---|
| EPA GeoServer WFS (`gis.epa.ie/geoserver/EPA/ows`) | `WFD_RiverSubBasins`, `RWB_WFD_LatestStatus`, `WFD_RWB_Pressures_Agriculture` | CC BY 4.0 |
| EPA WFD Open Data API (`wfdapi.edenireland.ie`) | Per-waterbody status history and nutrient trends | CC BY 4.0 |
| ESA WorldCover 2021 v200 | 10 m land cover (AWS open data COGs) | CC BY 4.0 |
| Sentinel-2 L2A, Earth Search STAC | 107 winter scenes (34 days), 153 summer scenes (47 days) | Copernicus open licence |

EPA geometry arrives in TM65 Irish Grid (EPSG:29902). It is reprojected to ITM (EPSG:2157) for
all analysis. A test pins the source CRS: it converts an EPA waterbody's grid reference and
checks the result against the latitude and longitude that EPA publishes.

## Method

1. **Units:** EPA river sub-basins, one per waterbody (the land draining to it). These are
   joined to the latest status and pressure flags by EU waterbody code. EPA areas match the
   computed polygon areas within 1 %.
2. **Land cover:** WorldCover is warped onto a 20 m ITM grid. Class shares per sub-basin come
   from a single rasterised zone grid and `bincount`. There is no per-polygon masking loop.
3. **Sentinel-2:** scenes are loaded one solar day at a time onto a 40 m grid using odc-stac.
   Clouds, shadow and water are masked using the Scene Classification Layer. Per-pixel counts
   accumulate in a stream, so a season never sits in memory at once. Bare soil means NDVI below
   0.25. The indicator is the share of clear observations where a pixel was bare, averaged over
   grassland and cropland pixels.
4. **Statistics:** Spearman correlation with status rank, a Mann–Whitney test of below-Good
   against Good-or-better, and a Fisher exact test for the pressure flag.

**A calibration catch.** The STAC catalogue advertises a −0.1 reflectance offset for processing
baseline ≥ 04.00, but these files already have it removed. In a clear July scene the median red
DN over vegetation was 509; applying the offset would make most green pixels negative and push
NDVI to 1. The pipeline now checks the clearest scene in each season before choosing the
offset, logs the decision, and records it in `results.json`. A unit test covers both cases.

## Run it

```bash
pip install -e ".[dev,db,api]"
suirwq fetch              # EPA layers for the catchment -> data/raw (already included)
suirwq run                # ~7 min on 2 cores; --skip-sentinel for a 10 s land-cover-only run
pytest                    # 24 unit tests, offline
```

Outputs in `data/processed/`:

- `subbasin_indicators.csv`
- `suir_subbasins.gpkg`
- `results.json`
- `winter_bare_frequency.tif`
- `summer_mean_ndvi.tif`
- `worldcover_20m.tif`

The web map reads `web/data/`.

**PostGIS and API**

```bash
docker compose up -d db
export DATABASE_URL=postgresql+psycopg2://suir:suir_local_only@localhost:5432/suir
suirwq load-db            # table, indexes, reporting views, field-survey table + trigger
pytest -m postgis         # 3 integration tests against the live database
uvicorn api.app:app       # /subbasins?status=Poor&agri_pressure=true, /subbasins/{code}, /summary
```

Without `DATABASE_URL`, the API serves the exported GeoJSON, so the map works with or without a
database.

**Field checks:** `qfield/` sets up an offline QField form that writes to
`suir.field_observations`. A database trigger tags each point with its waterbody, so
ground-cover estimates can be compared against the satellite bare-soil layer.

## Layout

```
src/suirwq/   epa.py (WFS + WFD API clients), waterbodies.py (join), grid.py, landcover.py,
              sentinel.py (masking, NDVI, streaming season stack), zonal.py, analysis.py,
              export.py, db.py, pipeline.py, cli.py
api/          FastAPI service (PostGIS or file backend)
web/          MapLibre map (static, deployable to GitHub Pages)
sql/          PostGIS views, field_observations table, tagging trigger
qfield/       field form setup
tests/        unit tests on real EPA fixtures + synthetic rasters; PostGIS integration tests
```

Author: Abdulrasaq Adam Olayinka — B.Sc. Agriculture (University of Ilorin, 2022); M.Sc. Soil Science (Soil Survey), thesis submitted, award pending. The companion project
[niger-ldm](https://github.com/Priest98/niger-ldm) uses the same pipeline pattern for land
degradation in Niger State, Nigeria.
