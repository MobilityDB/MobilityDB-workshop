-- The trips of the demo in MobilityDB, as a collection of MobilityAPI:
--
--   psql -f engines/mobilitydb.sql < trips.hexwkb
--
-- trips.hexwkb holds one trip per line in extended hex WKB, which carries its SRID, 4326

\set ON_ERROR_STOP on

CREATE EXTENSION IF NOT EXISTS mobilitydb CASCADE;

CREATE TEMP TABLE lines(id serial, hex text);
\copy lines(hex) FROM pstdin

DROP VIEW IF EXISTS past, live;
DROP TABLE IF EXISTS collections, trips;
CREATE TABLE collections (
  id text PRIMARY KEY, title text, description text, item_type text, crs integer);
INSERT INTO collections VALUES
  ('trips', 'BerlinMOD trips', 'The trips of vehicles in Brussels', 'movingfeature', 4326),
  ('past', 'BerlinMOD trips until 2 June', 'The trips the live page has stored', 'movingfeature', 4326),
  ('live', 'BerlinMOD trips from 3 June', 'The trips the live page sees arrive', 'movingfeature', 4326);

CREATE TABLE trips AS
  SELECT id, jsonb_build_object('name', 'Trip ' || id) AS properties,
    tgeompointFromHexWKB(hex) AS trip
  FROM lines;
ALTER TABLE trips ADD PRIMARY KEY (id);
CREATE INDEX ON trips USING gist (trip);
VACUUM ANALYZE trips;

-- No trip is under way at the time between the stored trips of the live page and those that arrive
CREATE VIEW past AS
  SELECT * FROM trips WHERE startTimestamp(trip) < timestamptz '2020-06-03 00:00:00+00';
CREATE VIEW live AS
  SELECT * FROM trips WHERE startTimestamp(trip) >= timestamptz '2020-06-03 00:00:00+00';

SELECT count(*) AS trips, sum(numInstants(trip)) AS instants FROM trips;
