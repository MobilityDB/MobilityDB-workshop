-- The trips of the demo in MobilityDuck, as the collection engines/mobilitydb.sql makes in
-- MobilityDB, from the file trips.hexwkb of the current directory:
--
--   duckdb trips.duckdb -unsigned -c "LOAD '<mobilityduck.duckdb_extension>'" \
--     -f engines/mobilityduck.sql

CREATE OR REPLACE TABLE collections (
  id text PRIMARY KEY, title text, description text, item_type text, crs integer);
INSERT INTO collections VALUES
  ('trips', 'BerlinMOD trips', 'The trips of vehicles in Brussels', 'movingfeature', 4326);

-- The SRID of a value is in the type of its column
CREATE OR REPLACE TABLE trips (
  id integer PRIMARY KEY, properties json, trip tgeompoint('EPSG:4326'));
INSERT INTO trips
  SELECT id, json_object('name', 'Trip ' || id), tgeompointFromHexWKB(hex)
  FROM (SELECT row_number() OVER () AS id, hex
    FROM read_csv('trips.hexwkb', header = false, columns = {'hex': 'text'},
      max_line_size = 10000000));

SELECT count(*) AS trips, sum(numInstants(trip)) AS instants FROM trips;
