#!/usr/bin/env python3
"""Load an exported index definition into the fork's Fuseki image and search it.

1. Writes test/out/config.ttl: test/fuseki-config.head.ttl with the index IRI,
   followed by the exported definition.
2. Starts the compose "fuseki" service (ghcr.io/kurrawong/fuseki-lucene-shacl),
   which indexes test/sample-books.ttl at startup.
3. Registers that Fuseki as a sqlib backend and runs test/search.rq and
   test/facet.rq through sqlib's POST /sparql, with every value passed as an
   argument.
4. Compares each result with the expected rows, then stops Fuseki.

The expected rows fit the books definition that examples/books.calls.json
builds: a TEXT field fed by rdfs:label and a facetable KEYWORD field fed by
the sequence path (ex:author ex:name).

Usage: export_test.py --definition books.ttl [--index urn:example:index:books]
                      [--sqlib-url http://localhost:3240] [--keep]
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
FIELD = "urn:jena:lucene:field#"
EX = "http://example.org/"
XSD_INTEGER = "http://www.w3.org/2001/XMLSchema#integer"


def http(method, url, body=None, accept="application/json"):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method,
                                     headers={"content-type": "application/json", "accept": accept})
    with urllib.request.urlopen(request) as response:
        text = response.read().decode()
        return json.loads(text) if text and "json" in response.headers.get("content-type", "") else text


def compose(*args):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True)


def literal(value):
    if isinstance(value, int):
        return {"type": "literal", "value": str(value), "datatype": XSD_INTEGER}
    return {"type": "literal", "value": value}


def arguments(values):
    """One SPARQL Results JSON document per parameter, each with one row."""
    return [{"head": {"vars": [name]}, "results": {"bindings": [{name: literal(value)}]}}
            for name, value in values.items()]


def run(sqlib, backend_id, query_file, values):
    result = http("POST", f"{sqlib}/sparql", {
        "query": (HERE / query_file).read_text(),
        "backendId": backend_id,
        "arguments": arguments(values),
    }, accept="application/sparql-results+json")
    if isinstance(result, str):
        result = json.loads(result)
    return [{name: cell["value"] for name, cell in row.items()} for row in result["results"]["bindings"]]


def wait_for_fuseki(port, timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://localhost:{port}/$/ping", timeout=5)
            return True
        except (urllib.error.URLError, ConnectionError):
            state = compose("ps", "--all", "--format", "{{.State}}", "fuseki").stdout.strip()
            if state and state != "running":
                return False
            time.sleep(2)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--definition", required=True)
    parser.add_argument("--index", default="urn:example:index:books")
    parser.add_argument("--sqlib-url", default="http://localhost:3240")
    parser.add_argument("--fuseki-port", default="3242")
    parser.add_argument("--keep", action="store_true", help="leave Fuseki running")
    args = parser.parse_args()
    if not re.fullmatch(r"[^\s<>\"{}|\\^`]+:[^\s<>\"{}|\\^`]+", args.index):
        sys.exit(f"not an IRI: {args.index}")

    out = HERE / "out"
    out.mkdir(exist_ok=True)
    head = (HERE / "fuseki-config.head.ttl").read_text().replace("INDEX_IRI", args.index)
    (out / "config.ttl").write_text(head + "\n" + pathlib.Path(args.definition).read_text())

    compose("--profile", "test", "up", "-d", "--force-recreate", "fuseki")
    try:
        if not wait_for_fuseki(args.fuseki_port):
            print(compose("logs", "fuseki").stdout[-4000:])
            sys.exit("FAIL: Fuseki did not start with the exported definition")
        print("Fuseki started with the exported definition")

        sqlib = args.sqlib_url.rstrip("/")
        backends = http("GET", f"{sqlib}/backends")
        backend = next((b for b in backends if b.get("name") == "index-config export test"), None)
        if backend is None:
            backend = http("POST", f"{sqlib}/backends", {
                "name": "index-config export test", "backendType": "http",
                "endpoint": "http://fuseki:3030/ds/query"})
        backend_id = backend["id"]

        cases = [
            ("search the default field for 'dune'", "search.rq",
             {"indexSelector": "books", "fieldSpec": "default", "queryString": "dune",
              "cqlFilter": "", "sortSpec": "", "pageSize": 10, "pageStart": 0},
             [{"entity": EX + "children-of-dune"}, {"entity": EX + "dune"}]),
            ("filter on authorName, fed by (ex:author ex:name)", "search.rq",
             {"indexSelector": "books", "fieldSpec": "default", "queryString": "*",
              "cqlFilter": json.dumps({"op": "=", "args": [{"property": FIELD + "authorName"}, "Neil Gaiman"]}),
              "sortSpec": "", "pageSize": 10, "pageStart": 0},
             [{"entity": EX + "good-omens"}]),
            ("facet counts on authorName", "facet.rq",
             {"indexSelector": "books", "fieldSpec": "default", "queryString": "*",
              "facetFields": json.dumps([FIELD + "authorName"]), "cqlFilter": "",
              "maxValues": 0, "minCount": 1},
             [{"field": FIELD + "authorName", "value": "Frank Herbert", "count": "2"},
              {"field": FIELD + "authorName", "value": "Neil Gaiman", "count": "1"},
              {"field": FIELD + "authorName", "value": "Terry Pratchett", "count": "1"}]),
        ]
        failures = 0
        for name, query_file, values, expected in cases:
            rows = run(sqlib, backend_id, query_file, values)
            ok = rows == expected
            failures += not ok
            print(f"{'PASS' if ok else 'FAIL'}: {name}")
            if not ok:
                print(f"  expected {expected}\n  got      {rows}")
        if failures:
            sys.exit(f"{failures} case(s) failed")
    finally:
        if not args.keep:
            compose("--profile", "test", "rm", "-sf", "fuseki")


if __name__ == "__main__":
    main()
