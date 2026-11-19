#!/usr/bin/env python3
"""Run the stored check-definition query over every case in breaches.py.

Loads all cases into one sqlib data graph, serves it from a read-only
Oxigraph backend, runs check-definition with no index argument through
POST /execute, and expects each case's index to report exactly its own rule
(the valid case: no rule).

Usage: check_rules_test.py [--sqlib-url http://localhost:3240] [--slug index-config]
"""
import argparse
import collections
import json
import sys
import urllib.parse
import urllib.request

from breaches import CASES


def http(base, method, path, body=None):
    request = urllib.request.Request(base + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"content-type": "application/json",
                                              "accept": "application/sparql-results+json, application/json"})
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read().decode())


def quoted(iri):
    return urllib.parse.quote(iri, safe="")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlib-url", default="http://localhost:3240")
    parser.add_argument("--slug", default="index-config")
    args = parser.parse_args()
    base = args.sqlib_url.rstrip("/")

    library = next(l for l in http(base, "GET", "/libraries") if l.get("slug") == args.slug)
    query = next(q for q in http(base, "GET", "/queries")
                 if q["name"] == "check-definition" and library["id"] in (q.get("isPartOf") or []))

    name = "index-config breach cases"
    graph = next((g for g in http(base, "GET", "/data-graphs") if g.get("name") == name), None)
    if graph is None:
        graph = http(base, "POST", "/data-graphs", {"name": name, "isPartOf": [library["id"]]})
    http(base, "POST", f"/data-graphs/{quoted(graph['id'])}/versions", {
        "contentString": "\n".join(case["turtle"] for case in CASES),
        "contentFormat": "text/turtle"})
    backend = next((b for b in http(base, "GET", "/backends") if b.get("name") == name), None)
    if backend is None:
        backend = http(base, "POST", "/backends", {
            "name": name, "backendType": "oxigraphMemory",
            "oxigraphConfig": json.dumps({"storeType": "memory", "mode": "readOnly",
                                          "sources": [{"dataGraphId": graph["id"]}]})})

    result = http(base, "POST", "/execute", {"targetId": query["id"], "backendId": backend["id"]})
    found = collections.defaultdict(set)
    for row in result["results"]["bindings"]:
        case_rule = row["index"]["value"].split(":")[3]
        found[case_rule].add(row["rule"]["value"])

    failures = 0
    for case in CASES:
        expected = set() if case["rule"] == "valid" else {case["rule"]}
        got = found.get(case["rule"], set())
        ok = got == expected
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}: {case['rule']}" + ("" if ok else f" reported {sorted(got)}"))
    print(f"{len(CASES) - failures} of {len(CASES)} cases as expected")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
