#!/usr/bin/env python3
"""Check that every pair of the demo plays the same trips.

It asks each engine for what a viewer reads, the features of the collection and the value of each
trip, through the address the viewer uses, and compares the answers with those of the first engine:
the features as JSON values and each trip byte for byte, in the binary form of MEOS. The features
come page by page, each page from the link of the one before, as the viewers follow it. It also asks
each engine for the live positions of the trips, each of which is where the stored trip is at that
time, for the collections past and live of the live page, which share the trips out, and for the page
of each viewer.
tools/compare_engines.py of MobilityAPI compares every document of a tier, over its own fixture;
this compares the trips of the demo.

    python3 check.py [<host of the demo>]

The exit status is the number of checks that fail.
"""

import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

ENGINES = {'mobilitydb': 8081, 'mobilityduck': 8082, 'mobilityspark': 8083,
           'mobilityflink': 8084, 'mobilitykafka': 8085, 'mobilitynebula': 8086}
# The stream engine that runs the live positions of an address, where one does
STREAMS = {'mobilityflink': 'flink', 'mobilitykafka': 'kafka', 'mobilitynebula': 'nebula'}
VIEWERS = ['leaflet/', 'openlayers/', 'mobilitydeck/', 'mobilitydeck/live/']
TRIPS = 154
POSITIONS = 5
# The binary form of a trip, which the viewers ask for (meos.js/viewer and MOVE)
BINARY = {'Accept': 'application/octet-stream'}


def fetch(url, headers=None, body=None, method=None):
    """The status and the body of a request, as #fetch of tools/compare_engines.py gives them."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers or {}, method=method),
                                    timeout=60) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def read_features(address, cid='trips'):
    """The features of a collection, page by page, as #tgeompointsFromCollection reads them."""
    page, features = f'{address}/collections/{cid}/items?exclude-properties=geometry', []
    while page:
        status, body = fetch(page)
        if status != 200:
            raise ValueError(f'{page}: status {status}: {body[:300]!r}')
        document = json.loads(body)
        features += document['features']
        page = next((urljoin(page, link['href']) for link in document.get('links', [])
                     if link['rel'] == 'next'), None)
    return features


def read_positions(address):
    """The first positions of the collection live, as #subscribe of live/main.ts asks for them, and
    the stream engine that runs them."""
    queries = f'{address}/collections/live/tgsequence/queries'
    status, body = fetch(queries, {'Content-Type': 'application/json'},
                         json.dumps({'intervalMs': 100, 'speed': 60}).encode())
    if status >= 300:
        raise ValueError(f'{queries}: status {status}: {body[:300]!r}')
    query = json.loads(body)
    positions = []
    with urllib.request.urlopen(urljoin(queries, query['channel']), timeout=60) as events:
        for line in events:
            if line.startswith(b'data: '):
                positions.append(json.loads(line[6:]))
            if len(positions) == POSITIONS:
                break
    fetch(f"{queries}/{query['queryId']}", method='DELETE')
    return positions, query['engine']


def is_stored(address, position):
    """Whether the stored trip is at the live position at its time, as #read_positions gives it."""
    status, body = fetch(f"{address}/collections/trips/items/{position['id']}/tgsequence")
    if status != 200:
        return False
    return any(at == position['datetime'] and point == position['coordinates']
               for part in json.loads(body)['geometrySequence']
               for at, point in zip(part['datetimes'], part['coordinates']))


def ask(address):
    """What an engine answers: the features, their trips, the live positions, whether each is where
    the stored trip is, and the stream engine that runs them. An engine that fails answers the error."""
    try:
        features = read_features(address)
        items = f'{address}/collections/trips/items'
        with ThreadPoolExecutor(4) as pool:
            trips = list(pool.map(lambda f: fetch(f"{items}/{f['id']}/tgsequence", BINARY), features))
        past, later = (read_features(address, cid) for cid in ('past', 'live'))
        positions, stream = read_positions(address)
        # The live page has the trips of past stored and draws those of live once it is past them
        live = (len(positions) == POSITIONS and past and
                {f['id'] for f in past + later} == {f['id'] for f in features} and
                len(past) + len(later) == len(features) and
                max(f['time'][1] for f in past) < min(p['datetime'] for p in positions) and
                all('watermark' in p and is_stored(address, p) for p in positions))
        return features, trips, live, stream
    except (OSError, ValueError) as error:
        return error


def main():
    """Check each engine and each viewer, one line each, as #main of compare_engines.py does."""
    host = sys.argv[1] if len(sys.argv) > 1 else 'localhost'
    failed = 0
    expected = None
    addresses = {engine: f'http://{host}:{port}' for engine, port in ENGINES.items()}
    with ThreadPoolExecutor(len(ENGINES)) as pool:
        answers = dict(zip(ENGINES, pool.map(ask, addresses.values())))
    for engine, answer in answers.items():
        if isinstance(answer, Exception):
            failed += 1
            print(f'FAIL {engine}: {answer}')
            continue
        features, trips, live, stream = answer
        expected = expected or (features, trips)
        same = (len(features) == TRIPS and all(status == 200 for status, _ in trips) and
                (features, trips) == expected)
        live = live and stream == STREAMS.get(engine, 'meos-local')
        failed += (not same) + (not live)
        print(f"{'ok  ' if same else 'FAIL'} {engine}: {len(features)} trips, "
              f'{sum(len(trip) for _, trip in trips)} bytes')
        print(f"{'ok  ' if live else 'FAIL'} {engine}: live positions, by {stream}")
        for viewer in VIEWERS:
            status, body = fetch(f'{addresses[engine]}/{viewer}')
            shown = status == 200 and b'<script type="module"' in body
            failed += not shown
            print(f"{'ok  ' if shown else 'FAIL'} {engine}: the page of {viewer} status {status}")
    sys.exit(failed)


if __name__ == '__main__':
    main()
