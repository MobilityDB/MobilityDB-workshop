# syntax=docker/dockerfile:1
# The images of the demo, one target each; compose.yaml builds them.

# The commit of each repository the demo shows
ARG MEOSJS_COMMIT=4593ac0fe297716e9e76d35e53d8a76abfc015eb
ARG LEAFLET_COMMIT=2ece30940f06b4fc47c6e77f8e99a5d81f55a012
ARG OPENLAYERS_COMMIT=b6972226058dc4c3b7a95ede3fc9eb8cbbdd5f2b
ARG DECK_COMMIT=0b2ded447297504850f8cf8c8cbdfa9d012b6dc6
ARG MOBILITYAPI_COMMIT=31446cfd32ac9a2f9fe2f683c91784c7201256bd

# The package MEOS.js, as tools/build_meosjs.sh of each viewer makes it
FROM node:24-bookworm AS meosjs
ARG MEOSJS_COMMIT
WORKDIR /src
RUN git init -q . \
    && git fetch -q --depth 1 https://github.com/MobilityDB/MEOS.js.git "$MEOSJS_COMMIT" \
    && git checkout -q FETCH_HEAD
COPY --from=wasm / wasm/
RUN npm ci --no-audit --no-fund && npm pack --pack-destination / \
    && mkdir -p /vendor/meos.js \
    && tar -xzf /meos.js-*.tgz -C /vendor/meos.js --strip-components=1 \
    && cd /vendor/meos.js && npm pkg delete devDependencies scripts

# The page of each viewer, under the path of its name
FROM node:24-bookworm AS leaflet
ARG LEAFLET_COMMIT
WORKDIR /src
RUN git clone -q https://github.com/MobilityDB/MobilityLeaflet.git . \
    && git checkout -q "$LEAFLET_COMMIT"
COPY --from=meosjs /vendor vendor
# The trips of the file are those every engine loads
RUN npm ci --no-audit --no-fund && npm run data && npm run build -- --base /leaflet/

FROM node:24-bookworm AS openlayers
ARG OPENLAYERS_COMMIT
WORKDIR /src
RUN git clone -q https://github.com/MobilityDB/MobilityOpenLayers.git . \
    && git checkout -q "$OPENLAYERS_COMMIT"
COPY --from=meosjs /vendor vendor
RUN npm ci --no-audit --no-fund && npm run build -- --base /openlayers/

FROM node:24-bookworm AS mobilitydeck
ARG DECK_COMMIT
WORKDIR /src
RUN git clone -q https://github.com/MobilityDB/MobilityDeck.git . \
    && git checkout -q "$DECK_COMMIT"
COPY --from=meosjs /vendor vendor
RUN npm ci --no-audit --no-fund && npm run build -- --base /mobilitydeck/

FROM nginx:1.29-alpine AS viewers
COPY viewers/nginx.conf /etc/nginx/conf.d/default.conf
COPY viewers/index.html /usr/share/nginx/html/
COPY --from=leaflet /src/dist /usr/share/nginx/html/leaflet
COPY --from=openlayers /src/dist /usr/share/nginx/html/openlayers
COPY --from=mobilitydeck /src/dist /usr/share/nginx/html/mobilitydeck

# MobilityDB with the trips
FROM mobilitydb/mobilitydb:18-3.7-master AS mobilitydb
COPY --from=leaflet /src/public/data/trips.hexwkb /demo/
COPY engines/mobilitydb.sql /demo/
# The entrypoint of the image runs its scripts in the order of their names, this one last
RUN echo 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /demo/mobilitydb.sql < /demo/trips.hexwkb' \
    > /docker-entrypoint-initdb.d/zz-demo.sh

# The tier, with its backends of MobilityDB, MobilityDuck and MobilitySpark
FROM golang:1.25-trixie AS tier
ARG MOBILITYAPI_COMMIT
WORKDIR /src
RUN git clone -q https://github.com/MobilityDB/MobilityAPI.git . \
    && git checkout -q "$MOBILITYAPI_COMMIT"
RUN go build -tags duckdb,spark -o /mfapi . \
    && go build -tags spark -o /sparkload ./tools/sparkload

FROM debian:trixie-slim AS api
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=tier /mfapi /usr/local/bin/mfapi
CMD ["mfapi"]

# MobilityDuck, the extension its main branch last built green, for the DuckDB release it is built
# for, and the trips in a DuckDB file, as the CI of MobilityAPI prepares its own
FROM debian:trixie-slim AS mobilityduck
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl jq unzip \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /demo
COPY engines/mobilityduck.sql ./
COPY --from=leaflet /src/public/data/trips.hexwkb ./
RUN --mount=type=secret,id=gh_token set -eu; \
    auth="Authorization: Bearer $(cat /run/secrets/gh_token)"; \
    actions=https://api.github.com/repos/MobilityDB/MobilityDuck/actions; \
    run=$(curl -fsSL -H "$auth" \
      "$actions/workflows/MainDistributionPipeline.yml/runs?branch=main&status=success&per_page=1" \
      | jq -r '.workflow_runs[0].id'); \
    archive=$(curl -fsSL -H "$auth" \
      "$actions/runs/$run/artifacts?name=mobilityduck-v1.5.6-extension-linux_amd64" \
      | jq -r '.artifacts[0].archive_download_url'); \
    curl -fsSL -H "$auth" -o extension.zip "$archive"; \
    curl -fsSL -o duckdb.zip \
      https://github.com/duckdb/duckdb/releases/download/v1.5.6/duckdb_cli-linux-amd64.zip; \
    unzip -q extension.zip; unzip -q duckdb.zip; \
    ./duckdb trips.duckdb -unsigned -c "LOAD '/demo/mobilityduck.duckdb_extension'" \
      -f mobilityduck.sql; \
    rm extension.zip duckdb.zip duckdb

FROM api AS api-mobilityduck
COPY --from=mobilityduck /demo /demo

# MobilitySpark, the runtime its main branch last kept, as the CI of MobilityAPI takes it: its jar,
# the jars it reaches MEOS through and the commit of MobilityDB they bind
FROM debian:trixie-slim AS sparkruntime
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl jq unzip \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /runtime
RUN --mount=type=secret,id=gh_token set -eu; \
    auth="Authorization: Bearer $(cat /run/secrets/gh_token)"; \
    artifacts=https://api.github.com/repos/MobilityDB/MobilitySpark/actions/artifacts; \
    archive=$(curl -fsSL -H "$auth" \
      "$artifacts?name=mobilityspark-runtime-linux_amd64&per_page=100" \
      | jq -r '.artifacts | map(select(.workflow_run.head_branch == "main" and (.expired | not))) \
        | max_by(.created_at) | .archive_download_url'); \
    curl -fsSL -H "$auth" -o runtime.zip "$archive"; \
    unzip -q runtime.zip; rm runtime.zip

# Spark, the release MobilitySpark builds against, from its package on PyPI
FROM debian:trixie-slim AS spark
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL --retry 5 -o pyspark.tar.gz https://files.pythonhosted.org/packages/ae/40/1414582f16c1d7b051c668c2e19c62d21a18bd181d944cb24f5ddbb2423f/pyspark-4.0.1.tar.gz \
    && echo "9d1f22d994f60369228397e3479003ffe2dd736ba79165003246ff7bd48e2c73  pyspark.tar.gz" \
      | sha256sum -c \
    && tar -xzf pyspark.tar.gz pyspark-4.0.1/deps && mv pyspark-4.0.1/deps /opt/spark \
    && rm -r pyspark.tar.gz pyspark-4.0.1

# MEOS from the commit the runtime names. JNR-FFI looks a function up when it is called, and the
# trips call those of the temporal points alone, so the optional families are left out
FROM debian:trixie-slim AS libmeos
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git \
      build-essential cmake libjson-c-dev libproj-dev \
    && rm -rf /var/lib/apt/lists/*
COPY --from=sparkruntime /runtime/MOBILITYDB_COMMIT /
WORKDIR /src
RUN git init -q . \
    && git fetch -q --depth 1 https://github.com/MobilityDB/MobilityDB.git "$(cat /MOBILITYDB_COMMIT)" \
    && git checkout -q FETCH_HEAD \
    && cmake -S . -B build -DMEOS=ON -DALL=OFF -DCMAKE_BUILD_TYPE=Release \
    && cmake --build build -j 4 && cmake --install build --prefix /usr/local

FROM debian:trixie-slim AS mobilityspark
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-21-jre-headless procps \
      libjson-c5 libproj25 proj-data \
    && rm -rf /var/lib/apt/lists/*
COPY --from=spark /opt/spark /opt/spark
COPY --from=sparkruntime /runtime /opt/mobilityspark
COPY --from=libmeos /usr/local /usr/local
RUN ldconfig
COPY --from=tier /sparkload /usr/local/bin/
WORKDIR /demo
COPY --from=leaflet /src/public/data/trips.hexwkb ./
COPY engines/mobilityspark.sql ./
# Spark Connect with MobilitySpark, as the CI of MobilityAPI starts it
CMD exec /opt/spark/bin/spark-submit \
  --class org.apache.spark.sql.connect.service.SparkConnectServer \
  --name "Spark Connect server" --master "local[2]" \
  --jars "$(ls /opt/mobilityspark/jars/*.jar | paste -sd, -)" \
  --conf spark.sql.extensions=org.mobilitydb.spark.catalyst.MobilitySparkExtensions \
  --conf spark.sql.session.timeZone=UTC \
  --conf spark.sql.warehouse.dir=/demo/warehouse \
  --conf spark.driver.extraJavaOptions=-Djava.library.path=/usr/local/lib
