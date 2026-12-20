# River Suir water-quality monitor: one-page summary

**Abdulrasaq Adam Olayinka**, B.Sc. Agriculture; M.Sc. Soil Science (thesis submitted, award pending) · github.com/Priest98/suir-wq · Live map: priest98.github.io/suir-wq

**Question.** Across the 168 river waterbodies of the Suir catchment (3,553 km², Tipperary,
Kilkenny and Waterford), which land uses go with failing the WFD "Good" status objective?

**What I built**

- A Python pipeline that pulls EPA WFD sub-basins, ecological status and pressure flags from the
  EPA GeoServer WFS and the WFD Open Data API, with paging and CQL filtering.
- Land-cover shares from ESA WorldCover at 20 m.
- Sentinel-2 winter bare-soil frequency and summer NDVI from 260 scenes, cloud-masked with the
  Scene Classification Layer.
- A PostGIS database with reporting views, a FastAPI service and a MapLibre web map.
- A QField field-survey schema whose trigger tags each observation with its waterbody.
- 27 automated tests, including PostGIS integration tests, run in CI.

**What it found**

- 69 % of waterbodies (68 % of the catchment by area) are below Good status.
- Sub-basins below Good have a median cropland share of 4.8 %, against 0.9 % for those at Good
  or better (Spearman ρ = −0.32). They also have less tree cover (13 % vs 22 %, ρ = +0.33) and
  more built-up land (ρ = −0.34). n = 168, p < 0.001.
- Winter bare soil was rare on this grassland catchment and did not separate good from failing
  waterbodies (ρ = 0.02). I report this as a negative result rather than drop it.
- EPA's agricultural-pressure flag agrees with status almost perfectly (68 of 69). I excluded it
  as evidence because EPA assigns significant pressures mainly to waterbodies that are already
  failing.

**Judgement calls worth noting**

- **Calibration.** The imagery catalogue advertised a reflectance offset that had already been
  applied to the files. Using it would have set NDVI to about 1 everywhere. I found this by
  checking a clear scene, added an automatic check, and covered it with a test.
- **CRS.** EPA data arrives in TM65 Irish Grid. I confirmed this against EPA's own published
  coordinates before reprojecting to ITM.
- **Limits.** These are associations, not causes. Lowland position confounds cropland and towns,
  and spatial dependence makes p-values optimistic. The method and limits are stated on the map
  itself.

**Relevance to the role.** Catchment-scale WFD analysis, EPA open data, remote sensing,
PostGIS, web GIS and field data capture: the workflow behind catchment assessment and
agricultural water-quality programmes. I built it with open tools, and it ports directly to
ArcGIS Pro or ArcGIS Online.
