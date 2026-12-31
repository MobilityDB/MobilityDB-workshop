# Any viewer over any engine

The same trips, 154 vehicles in Brussels, played by the viewer you choose from the engine you choose.
Every engine computes with [MEOS](https://github.com/MobilityDB/MobilityDB) and answers through
[MobilityAPI](https://github.com/MobilityDB/MobilityAPI), so a viewer reads the same trips whatever
engine holds them.

| Engine | Address |
|---|---|
| [MobilityDB](https://github.com/MobilityDB/MobilityDB), on PostgreSQL | `http://localhost:8081` |
| [MobilityDuck](https://github.com/MobilityDB/MobilityDuck), on DuckDB | `http://localhost:8082` |
| [MobilitySpark](https://github.com/MobilityDB/MobilitySpark), on Apache Spark | `http://localhost:8083` |
| [MobilityFlink](https://github.com/MobilityDB/MobilityFlink), on Apache Flink | `http://localhost:8084` |
| [MobilityKafka](https://github.com/MobilityDB/MobilityKafka), on Kafka Streams | `http://localhost:8085` |
| [MobilityNebula](https://github.com/MobilityDB/MobilityNebula), on NebulaStream | `http://localhost:8086` |

The last three are stream engines, which hold no trips: at their addresses the stored trips are those of
MobilityDB, and the live positions pass through a job of the engine, which builds each one as a temporal
point of MEOS.

| Viewer | Path, after the address of an engine |
|---|---|
| [MobilityLeaflet](https://github.com/MobilityDB/MobilityLeaflet) | `/leaflet/?cid=trips` |
| [MobilityOpenLayers](https://github.com/MobilityDB/MobilityOpenLayers) | `/openlayers/?cid=trips` |
| [MobilityDeck](https://github.com/MobilityDB/MobilityDeck) | `/mobilitydeck/?cid=trips` |
| MobilityDeck, the trips until 2 June stored and those from 3 June arriving live | `/mobilitydeck/live/?stored=past&live=live` |
| [MOVE](https://github.com/MobilityDB/move), in your QGIS | `/collections/trips` |
| The notebook `viewers/trips.ipynb`, in your Jupyter | none |

## Start

You need Docker with Compose, and the [GitHub CLI](https://cli.github.com/) logged in once with
`gh auth login`: the engines come from the builds GitHub keeps for each commit, which it gives to
signed-in users. From this directory:

```bash
GH_TOKEN=$(gh auth token) docker compose up --build
```

The first start builds the engines and the viewers and takes a while. Then open
<http://localhost:8081>, whose page links to every pair. The browser needs WebAssembly Memory64:
Chrome or Chromium 133 or later, or a recent Firefox.

`docker compose down` stops the demo.

## MOVE

MOVE runs in the QGIS of your computer. Its
[README](https://github.com/MobilityDB/move#readme) states how to install it, with PyMEOS-CFFI. In
QGIS, *Database > Move > Open Trips Collection* asks for the URL of a collection: give
`http://localhost:8082/collections/trips` for the trips MobilityDuck holds, and play them with the
temporal controller.

MOVE asks for the trips one by one, which takes about a minute with MobilitySpark and two seconds with the
other engines.

## Notebook

`viewers/trips.ipynb` reads the trips from MobilityAPI into
[PyMEOS](https://github.com/MobilityDB/PyMEOS) and plays them with Matplotlib. Its first cell installs
what it needs. `ENGINE` in its second cell is the address of the engine, or set it when you start:

```bash
ENGINE=http://localhost:8082 jupyter lab viewers/trips.ipynb
```

## Check

```bash
python3 check.py
```

asks every engine for its trips, page by page as the viewers read them, compares them byte for byte,
and asks for the page of every viewer and for the live positions, each of which must be where the stored
trip is at that time.

## How it fits together

- `compose.yaml` starts the engines, one MobilityAPI for each, and the web server of the viewers.
- `Dockerfile` builds each of them from the commit it names. The jobs of the stream engines are those of
  [MobilityAPI](https://github.com/MobilityDB/MobilityAPI/tree/master/tutorial-stream).
- `engines/` loads the trips into each engine.
- `viewers/` holds the web server and the notebook. The port names the engine and the path names the viewer, so the
  links of an answer stay on the engine that gave it.
