#!/usr/bin/env python3
"""Delete every index definition from the index-config library's store.

Finds the library by slug, takes its default backend (the Oxigraph store that
load_library.py creates) and runs `CLEAR ALL` on it through sqlib's
POST /sparql. examples/books.calls.json and examples/refusals.calls.json
expect an empty store, so a second run against a store that keeps its data
starts with this.

A read-only sqlib (SQLIB_READ_ONLY=true) runs it too: read-only refuses writes
to sqlib's own libraries, queries and backends, not updates that a backend's
store accepts.

Usage: clear_definitions.py [--url http://localhost:3240] [--slug index-config]
"""
import argparse
import json
import sys
import urllib.error
import urllib.request


def call(base, method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data=data, method=method, headers={
        "content-type": "application/json", "accept": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            text = response.read().decode()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} answered {error.code}: {error.read().decode()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3240")
    parser.add_argument("--slug", default="index-config")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    library = next((entry for entry in call(base, "GET", "/libraries") if entry.get("slug") == args.slug), None)
    if library is None or not library.get("defaultBackend"):
        sys.exit(f"no library with slug {args.slug!r} and a default backend at {base}; load it first")
    # Fixed text with no values, so there is nothing to pass as a parameter.
    call(base, "POST", "/sparql", {"query": "CLEAR ALL", "backendId": library["defaultBackend"]})
    print(f"cleared {library['defaultBackend']}")


if __name__ == "__main__":
    main()
