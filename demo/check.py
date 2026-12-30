#!/usr/bin/env python3
"""Check that every pair of the demo plays the same trips.

It asks each engine for what a viewer reads, the features of the collection and the value of each
trip, through the address the viewer uses, and compares the answers with those of the first engine:
the features as JSON values and each trip byte for byte, in the binary form of MEOS. The features
come page by page, each page from the link of the one before, as the viewers follow it. It also asks
each engine for the live positions of the trips, and for the page of each viewer.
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

ENGINES = {'mobilitydb': 8081, 'mobilityduck': 8082, 'mobilityspark': 8083}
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


def read_features(address):
    """The features of the collection, page by page, as #tgeompointsFromCollection reads them."""
    page, features = f'{address}/collections/trips/items?exclude-properties=geometry', []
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
    """The first live positions of the collection, as #subscribe of live/main.ts asks for them."""
    queries = f'{address}/collections/trips/tgsequence/queries'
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
    return positions


def main():
    """Check each engine and each viewer, one line each, as #main of compare_engines.py does."""
    host = sys.argv[1] if len(sys.argv) > 1 else 'localhost'
    failed = 0
    expected = None
    for engine, port in ENGINES.items():
        address = f'http://{host}:{port}'
        items = f'{address}/collections/trips/items'
        try:
            features = read_features(address)
            with ThreadPoolExecutor(4) as pool:
                trips = list(pool.map(
                    lambda f: fetch(f"{items}/{f['id']}/tgsequence", BINARY), features))
            positions = read_positions(address)
        except (OSError, ValueError) as error:
            failed += 1
            print(f'FAIL {engine}: {error}')
            continue
        answer = (features, trips)
        expected = expected or answer
        same = (len(features) == TRIPS and all(status == 200 for status, _ in trips) and
                answer == expected)
        live = all({'id', 'datetime', 'coordinates', 'watermark'} <= set(p) for p in positions)
        failed += (not same) + (not live)
        print(f"{'ok  ' if same else 'FAIL'} {engine}: {len(features)} trips, "
              f'{sum(len(trip) for _, trip in trips)} bytes')
        print(f"{'ok  ' if live else 'FAIL'} {engine}: live positions")
        for viewer in VIEWERS:
            status, body = fetch(f'{address}/{viewer}')
            shown = status == 200 and b'<script type="module"' in body
            failed += not shown
            print(f"{'ok  ' if shown else 'FAIL'} {engine}: the page of {viewer} status {status}")
    sys.exit(failed)


if __name__ == '__main__':
    main()
