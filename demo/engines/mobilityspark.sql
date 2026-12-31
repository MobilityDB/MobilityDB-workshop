-- The trips of the demo in MobilitySpark, as the collection engines/mobilitydb.sql makes in
-- MobilityDB, from the file /demo/trips.hexwkb. One statement per line, as tools/sparkload of
-- MobilityAPI runs them:
--   sparkload mobilityspark:15002 /demo/mobilityspark.sql
-- Compose runs them again at each start, so they keep the tables a running server has
CREATE TABLE IF NOT EXISTS collections USING parquet AS SELECT * FROM VALUES ('trips', 'BerlinMOD trips', 'The trips of vehicles in Brussels', 'movingfeature', 4326), ('past', 'BerlinMOD trips until 2 June', 'The trips the live page has stored', 'movingfeature', 4326), ('live', 'BerlinMOD trips from 3 June', 'The trips the live page sees arrive', 'movingfeature', 4326) AS t(id, title, description, item_type, crs)
CREATE TABLE IF NOT EXISTS trips USING parquet AS SELECT id, to_json(named_struct('name', concat('Trip ', id))) AS properties, tgeompointFromHexWKB(value) AS trip FROM (SELECT CAST(row_number() OVER (ORDER BY monotonically_increasing_id()) AS int) AS id, value FROM text.`/demo/trips.hexwkb`)
CREATE TABLE IF NOT EXISTS past USING parquet AS SELECT * FROM trips WHERE startTimestamp(trip) < timestamp '2020-06-03 00:00:00+00:00'
CREATE TABLE IF NOT EXISTS live USING parquet AS SELECT * FROM trips WHERE startTimestamp(trip) >= timestamp '2020-06-03 00:00:00+00:00'
