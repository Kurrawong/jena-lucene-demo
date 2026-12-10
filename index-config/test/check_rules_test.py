#!/usr/bin/env python3
"""Run every check query over the failing and passing examples in rule_cases.py.

Loads all examples into one sqlib data graph, served from a read-only Oxigraph
backend, and runs through POST /execute:
- each stored check-<rule> query with no index argument, which must return
  rows for its own rule's failing example and for nothing else;
- the combined check-definition query, which must return exactly the rows of
  all the check-<rule> queries together.

So every failing example is reported by its rule and by no other, and every
passing example by none.

Usage: check_rules_test.py [--sqlib-url http://localhost:3240] [--slug index-config]
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request

from rule_cases import CASES, definitions


def http(base, method, path, body=None):
    request = urllib.request.Request(base + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"content-type": "application/json",
                                              "accept": "application/sparql-results+json, application/json"})
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read().decode())


def quoted(iri):
    return urllib.parse.quote(iri, safe="")


def query_name(rule):
    return "check-" + re.sub(r"([A-Z])", lambda m: "-" + m.group(1).lower(), rule)


def rows(base, query_id, backend_id):
    result = http(base, "POST", "/execute", {"targetId": query_id, "backendId": backend_id})
    return {(r["index"]["value"], r["rule"]["value"], r["focus"]["value"]) for r in result["results"]["bindings"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlib-url", default="http://localhost:3240")
    parser.add_argument("--slug", default="index-config")
    args = parser.parse_args()
    base = args.sqlib_url.rstrip("/")

    library = next(l for l in http(base, "GET", "/libraries") if l.get("slug") == args.slug)
    queries = {q["name"]: q["id"] for q in http(base, "GET", "/queries")
               if library["id"] in (q.get("isPartOf") or [])}
    stored_checks = sorted(name for name in queries if name.startswith("check-") and name != "check-definition")
    expected_checks = sorted(query_name(c["rule"]) for c in CASES)
    if stored_checks != expected_checks:
        sys.exit(f"FAIL: stored checks and cases differ: only stored {sorted(set(stored_checks) - set(expected_checks))},"
                 f" only in cases {sorted(set(expected_checks) - set(stored_checks))}")

    name = "index-config rule cases"
    graph = next((g for g in http(base, "GET", "/data-graphs") if g.get("name") == name), None)
    if graph is None:
        graph = http(base, "POST", "/data-graphs", {"name": name, "isPartOf": [library["id"]]})
    http(base, "POST", f"/data-graphs/{quoted(graph['id'])}/versions", {
        "contentString": "\n".join(turtle for _, _, _, turtle in definitions()),
        "contentFormat": "text/turtle"})
    backend = next((b for b in http(base, "GET", "/backends") if b.get("name") == name), None)
    if backend is None:
        backend = http(base, "POST", "/backends", {
            "name": name, "backendType": "oxigraphMemory",
            "oxigraphConfig": json.dumps({"storeType": "memory", "mode": "readOnly",
                                          "sources": [{"dataGraphId": graph["id"]}]})})

    failures = 0
    union = set()
    for case in CASES:
        found = rows(base, queries[query_name(case["rule"])], backend["id"])
        union |= found
        cases_hit = {tuple(index.split(":")[3:5]) for index, _, _ in found}
        ok = cases_hit == {(case["rule"], "fail")}
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}: {query_name(case['rule'])}"
              + ("" if ok else f" reported {sorted(cases_hit)}"))

    combined = rows(base, queries["check-definition"], backend["id"])
    ok = combined == union
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}: check-definition returns the rows of all {len(CASES)} checks"
          + ("" if ok else f"; only combined {sorted(combined - union)}, only per rule {sorted(union - combined)}"))
    print(f"{len(CASES) + 1 - failures} of {len(CASES) + 1} as expected, over {2 * len(CASES)} examples")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
