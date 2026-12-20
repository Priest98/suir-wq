# Field checks with QField

The satellite indicators flag sub-basins where farmland soil is bare in winter. A field visit
confirms what is actually on the ground. This folder sets up an offline QField form that writes
to `suir.field_observations` in PostGIS (created by `sql/schema.sql`).

## Set up the QGIS project (about 30 minutes)

1. Start PostGIS and load the data: `docker compose up -d db`, then `suirwq load-db`.
2. In QGIS, add `suir.subbasins` (styled by `status`) and `suir.field_observations`.
3. Set the edit widgets on `field_observations`:

| Field | Widget | Setting |
|---|---|---|
| `obs_id`, `waterbody_code` | Hidden | filled by the database (UUID default and trigger) |
| `observed_at` | Date/Time | default `now()`, calendar popup |
| `observer` | Text edit | "Reuse last entered value" on |
| `obs_type` | Value map | bare_soil, poaching, slurry_runoff, bank_erosion, cattle_access, discoloured_water, other |
| `severity` | Value map | 1 Low, 2 Medium, 3 High |
| `ground_cover_pct` | Range | 0–100, step 5 |
| `photo` | Attachment | relative path, camera enabled |
| `notes` | Text edit | multiline |

4. Add a constraint on `ground_cover_pct`: `"obs_type" <> 'bare_soil' OR "ground_cover_pct" IS NOT NULL`,
   so every bare-soil record carries a ground-cover estimate.
5. Package with the QFieldSync plugin (offline editing), copy to the phone, collect, then
   synchronise back. On insert, the trigger tags each point with the waterbody it falls in.

## Rolling observations up to waterbodies

```sql
SELECT s.code, s.name, s.status, s.winter_bare_pct,
       count(o.*)                                        AS n_obs,
       count(*) FILTER (WHERE o.obs_type = 'bare_soil')  AS n_bare_soil,
       avg(o.ground_cover_pct)                           AS mean_ground_cover
FROM suir.subbasins s
LEFT JOIN suir.field_observations o ON o.waterbody_code = s.code
GROUP BY s.code, s.name, s.status, s.winter_bare_pct
ORDER BY n_bare_soil DESC;
```

This is how the satellite bare-soil indicator would be ground-truthed: compare field ground-cover
estimates against `winter_bare_frequency.tif` at the same points.
