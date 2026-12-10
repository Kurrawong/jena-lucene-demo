#!/usr/bin/env python3
"""Write the index-config library, with its updates, as a sqlib export bundle.

A page that holds a definition in its own store runs the bundle with
@sparql-query-lib/runtime: the updates edit the store and the check-* queries
read it, with no sqlib server. The sqlib at --url must have exported updates
(recalcitrantsupplant/sqlib#232) and hold the library; load_library.py loads it.

Usage: export_bundle.py [--url http://localhost:3240] [--out bundle.json]
"""
import argparse
import json
import pathlib
import urllib.parse
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:3240")
    here = pathlib.Path(__file__).resolve().parent.parent
    parser.add_argument("--out", default=str(here / "bundle.json"))
    args = parser.parse_args()
    base = args.url.rstrip("/")
    slug = json.loads((here / "library.json").read_text())["library"]["slug"]
    with urllib.request.urlopen(f"{base}/libraries") as res:
        listing = json.load(res)
    listing = listing if isinstance(listing, list) else listing.get("items", [])
    library = next(entry for entry in listing if entry.get("slug") == slug)
    url = f"{base}/libraries/{urllib.parse.quote(library['id'], safe='')}/export-bundle?updates=true"
    with urllib.request.urlopen(url) as res:
        body = json.load(res)
    if body.get("skipped"):
        raise SystemExit(f"sqlib skipped entries: {body['skipped']}")
    bundle = body["bundle"]
    if "updates" not in bundle:
        raise SystemExit("the export has no updates: this sqlib predates exported updates (sqlib#232)")
    bundle.pop("generatedAt", None)
    pathlib.Path(args.out).write_text(json.dumps(bundle, indent=1, sort_keys=True) + "\n")
    print(f"wrote {args.out}: {len(bundle['queries'])} queries, {len(bundle['updates'])} updates")


if __name__ == "__main__":
    main()
