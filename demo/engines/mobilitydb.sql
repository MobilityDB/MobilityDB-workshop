-- The trips of the demo in MobilityDB, as a collection of MobilityAPI:
--
--   psql -f engines/mobilitydb.sql < trips.hexwkb
--
-- trips.hexwkb holds one trip per line in extended hex WKB, which carries its SRID, 4326

\set ON_ERROR_STOP on

CREATE EXTENSION IF NOT EXISTS mobilitydb CASCADE;

CREATE TEMP TABLE lines(id serial, hex text);
\copy lines(hex) FROM pstdin

DROP TABLE IF EXISTS collections, trips;
CREATE TABLE collections (
  id text PRIMARY KEY, title text, description text, item_type text, crs integer);
INSERT INTO collections VALUES
  ('trips', 'BerlinMOD trips', 'The trips of vehicles in Brussels', 'movingfeature', 4326);

CREATE TABLE trips AS
  SELECT id, jsonb_build_object('name', 'Trip ' || id) AS properties,
    tgeompointFromHexWKB(hex) AS trip
  FROM lines;
ALTER TABLE trips ADD PRIMARY KEY (id);
CREATE INDEX ON trips USING gist (trip);
VACUUM ANALYZE trips;

SELECT count(*) AS trips, sum(numInstants(trip)) AS instants FROM trips;
