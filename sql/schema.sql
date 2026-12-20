-- Reporting views and the field-survey table, run after suir.subbasins is loaded.

CREATE INDEX IF NOT EXISTS subbasins_geom_idx ON suir.subbasins USING gist (geometry);
ALTER TABLE suir.subbasins DROP CONSTRAINT IF EXISTS subbasins_pk;
ALTER TABLE suir.subbasins ADD CONSTRAINT subbasins_pk PRIMARY KEY (code);

-- Waterbodies below the WFD "Good" objective, worst first, with their land-use context
CREATE OR REPLACE VIEW suir.v_priority_waterbodies AS
SELECT code, name, status, agri_pressure, area_km2,
       round(pct_farmland::numeric, 1)   AS pct_farmland,
       round(winter_bare_pct::numeric, 1) AS winter_bare_pct,
       geometry
FROM suir.subbasins
WHERE below_good
ORDER BY status_rank, winter_bare_pct DESC NULLS LAST;

-- Status summary by agricultural-pressure flag
CREATE OR REPLACE VIEW suir.v_status_by_pressure AS
SELECT agri_pressure,
       count(*)                                   AS n_waterbodies,
       round(100.0 * avg(below_good::int), 1)     AS pct_below_good,
       round(sum(area_km2)::numeric, 1)           AS area_km2
FROM suir.subbasins
GROUP BY agri_pressure;

-- Field observations captured in QField (see qfield/README.md)
CREATE TABLE IF NOT EXISTS suir.field_observations (
    obs_id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    observed_at    timestamptz NOT NULL DEFAULT now(),
    observer       text        NOT NULL,
    obs_type       text        NOT NULL CHECK (obs_type IN
                     ('bare_soil', 'poaching', 'slurry_runoff', 'bank_erosion',
                      'cattle_access', 'discoloured_water', 'other')),
    severity       smallint    NOT NULL CHECK (severity BETWEEN 1 AND 3),
    ground_cover_pct smallint  CHECK (ground_cover_pct BETWEEN 0 AND 100),
    notes          text,
    photo          text,
    geom           geometry(Point, 2157) NOT NULL,
    waterbody_code text
);
CREATE INDEX IF NOT EXISTS field_obs_geom_idx ON suir.field_observations USING gist (geom);
ALTER TABLE suir.field_observations DROP CONSTRAINT IF EXISTS field_obs_waterbody_fk;
ALTER TABLE suir.field_observations ADD CONSTRAINT field_obs_waterbody_fk
    FOREIGN KEY (waterbody_code) REFERENCES suir.subbasins (code);

-- Tag each observation with the sub-basin it falls in, so field checks roll up to waterbodies
CREATE OR REPLACE FUNCTION suir.tag_waterbody() RETURNS trigger AS $$
BEGIN
    SELECT s.code INTO NEW.waterbody_code
    FROM suir.subbasins s WHERE ST_Intersects(s.geometry, NEW.geom) LIMIT 1;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS field_obs_tag ON suir.field_observations;
CREATE TRIGGER field_obs_tag BEFORE INSERT OR UPDATE OF geom ON suir.field_observations
FOR EACH ROW EXECUTE FUNCTION suir.tag_waterbody();
