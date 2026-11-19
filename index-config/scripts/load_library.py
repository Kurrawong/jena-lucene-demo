#!/usr/bin/env python3
"""Load index-config/library.json into a sqlib server through its REST API.

Creates the library with its slug, a writable Oxigraph backend as the
library's default backend, and one query per manifest entry. Each query gets
a new version carrying its `tool` object, so sqlib publishes it at
/mcp/{slug} and /tools/{slug}/{name} after the server restarts.

Running it again finds the library by slug and the queries by name, and saves
a new version of each query only when its text or tool object changed.

Each tool's first call in the examples file (examples/books.calls.json) becomes
the query's browser-default argument set, which a form on the tools, such as the
demo site's Index configuration page, starts from.

Usage: load_library.py [--url http://localhost:3240] [--manifest library.json] [--examples examples/books.calls.json]
"""
import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request


def call(base, method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    # sqlib refuses a JSON content type on a request with no body, such as DELETE.
    headers = {"accept": "application/json"}
    if data is not None:
        headers["content-type"] = "application/json"
    request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request) as response:
            text = response.read().decode()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} answered {error.code}: {error.read().decode()}")


def quoted(iri):
    return urllib.parse.quote(iri, safe="")


def items(listing):
    """sqlib lists are bare arrays on some routes and wrapped on others."""
    if isinstance(listing, list):
        return listing
    for key in ("items", "data", "results"):
        if isinstance(listing, dict) and isinstance(listing.get(key), list):
            return listing[key]
    return []


def term(kind, value):
    if kind == "iri":
        return {"type": "uri", "value": value}
    if kind == "boolean":
        return {"type": "literal", "value": "true" if value else "false", "datatype": "http://www.w3.org/2001/XMLSchema#boolean"}
    if kind == "integer":
        return {"type": "literal", "value": str(value), "datatype": "http://www.w3.org/2001/XMLSchema#integer"}
    return {"type": "literal", "value": str(value)}


def set_example(base, library_id, query_id, tool, arguments):
    """Stores a tool's example arguments as the query's browser-default argument set, leaving an equal set in place."""
    if not arguments:
        return
    params = tool.get("params", {})
    tuples = [{"variables": [name], "rows": [{"values": {name: term(params[name]["kind"], v)}} for v in (value if isinstance(value, list) else [value])]}
              for name, value in arguments.items()]
    current = call(base, "GET", f"/queries/{quoted(query_id)}/browser-defaults").get("argumentSet")
    if current:
        stored = call(base, "GET", f"/argument-sets/{quoted(current)}")
        norm = lambda ts: sorted(json.dumps({"v": t["variables"], "r": [r["values"] for r in t.get("rows", [])]}, sort_keys=True) for t in ts)
        if norm(stored.get("tupleBindings", [])) == norm(tuples):
            return
    created = call(base, "POST", "/argument-sets", {
        "name": f"{tool['name']} example", "libraryId": library_id, "scope": "query",
        "targetId": query_id, "tupleBindings": tuples, "scalarBindings": [],
    })
    call(base, "PUT", f"/queries/{quoted(query_id)}/browser-defaults", {"argumentSet": created["id"]})
    if current:
        call(base, "DELETE", f"/argument-sets/{quoted(current)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3240")
    here = pathlib.Path(__file__).resolve().parent.parent
    parser.add_argument("--manifest", default=str(here / "library.json"))
    parser.add_argument("--examples", default=str(here / "examples" / "books.calls.json"))
    args = parser.parse_args()
    examples = {}
    for c in json.loads(pathlib.Path(args.examples).read_text()):
        examples.setdefault(c["tool"], c["arguments"])
    base = args.url.rstrip("/")
    manifest_path = pathlib.Path(args.manifest)
    manifest = json.loads(manifest_path.read_text())
    root = manifest_path.parent

    spec = manifest["library"]
    library = next((entry for entry in items(call(base, "GET", "/libraries"))
                    if entry.get("slug") == spec["slug"]), None)
    if library is None:
        library = call(base, "POST", "/libraries",
                       {"name": spec["name"], "description": spec["description"]})
        print(f"created library {library['id']}")
    library_id = library["id"]

    backend_spec = manifest["backend"]
    backend_id = library.get("defaultBackend")
    if not backend_id:
        backend = call(base, "POST", "/backends", {
            "name": backend_spec["name"],
            "description": backend_spec["description"],
            "backendType": backend_spec["backendType"],
            "oxigraphConfig": json.dumps(backend_spec["oxigraphConfig"]),
        })
        backend_id = backend["id"]
        print(f"created backend {backend_id}")

    call(base, "PUT", f"/libraries/{quoted(library_id)}", {
        "name": spec["name"], "description": spec["description"],
        "slug": spec["slug"], "defaultBackend": backend_id,
    })

    existing = {entry["name"]: entry for entry in items(call(base, "GET", "/queries"))
                if library_id in (entry.get("isPartOf") or [])}
    for entry in manifest["queries"]:
        text = (root / entry["file"]).read_text()
        query = existing.get(entry["name"])
        if query is None:
            query = call(base, "POST", "/queries", {
                "name": entry["name"], "description": entry["description"],
                "isPartOf": [library_id],
            })
            current = None
        else:
            current = None
            if query.get("currentVersion"):
                versions = items(call(base, "GET", f"/queries/{quoted(query['id'])}/versions"))
                current = next((v for v in versions if v.get("id") == query["currentVersion"]), None)
        set_example(base, library_id, query["id"], entry["tool"], examples.get(entry["name"]))
        if current and current.get("queryString") == text and current.get("tool") == entry["tool"]:
            print(f"unchanged {entry['name']}")
            continue
        call(base, "POST", f"/queries/{quoted(query['id'])}/versions", {
            "queryVersion": {"queryString": text, "comment": f"from {entry['file']}",
                             "tool": entry["tool"]},
        })
        print(f"saved {entry['name']}")

    print(json.dumps({"library": library_id, "slug": spec["slug"], "backend": backend_id}))


if __name__ == "__main__":
    main()
