#!/usr/bin/env python3
"""Writes req/requirements.json, the site's copy of the pm3 requirements, for wrybill's dev mode.

The copy is written from pm3, never by hand. For each slug in req/marks.json this reads the
requirement's title, description and state with pm3's `show` tool, splits the "Met when"
sentence from the description, and adds where the site marks it:

- each `part` in req/marks.json, which wrybill gives the `data-req` attribute at run time;
- each `data-req` in the site's own pages (wrybill/*.html), at the path wrybill.json draws it.

A requirement with no mark on any screen needs a `surface` in req/marks.json that says where it lives.

Sources, in order:
  --pm3 URL    pm3's published tool route for `show`, such as https://pm.example/tools/pm/show,
               with the bearer token in the PM3_TOKEN environment variable.
  --from DIR   one file per slug, DIR/<slug>.json, holding what `show` returned: a SPARQL
               results document, or the MCP tool result whose "body" is one.

Standard library only.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DCT = "http://purl.org/dc/terms/"
PM = "urn:rdfproj:vocab:"


def results(doc):
    """The bindings of a `show` result, unwrapping an MCP tool result."""
    if isinstance(doc, dict) and isinstance(doc.get("body"), str):
        doc = json.loads(doc["body"])
    return doc["results"]["bindings"]


def fetch(url, token, item):
    req = urllib.request.Request(f"{url}?{urllib.parse.urlencode({'item': item})}",
                                 headers={"accept": "application/sparql-results+json", "authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def requirement(slug, bindings):
    props = {}
    for b in bindings:
        if "event" in b:
            continue
        props.setdefault(b["property"]["value"], b["value"]["value"])
    desc = props.get(DCT + "description", "")
    met = ""
    m = re.search(r"\n\s*Met when:?\s*(.+)\Z", desc, re.S)
    if m:
        met = m.group(1).strip()
        desc = desc[: m.start()].strip()
    state = props.get(PM + "state", "").rsplit(":", 1)[-1]
    return {"slug": slug, "title": props.get(DCT + "title", slug), "state": state, "description": desc, "metWhen": met}


def page_marks(settings):
    """data-req marks in the site's own pages, at the path each page is drawn."""
    out = []
    for path, file in settings.get("site", {}).get("pages", {}).items():
        text = (ROOT / "wrybill" / file).read_text()
        for value in re.findall(r'data-req="([^"]+)"', text):
            out.append({"req": value.split(), "path": path})
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--pm3", help="URL of pm3's `show` tool route")
    src.add_argument("--from", dest="from_dir", help="directory of saved `show` results, one <slug>.json each")
    p.add_argument("--out", default=str(ROOT / "req" / "requirements.json"))
    args = p.parse_args()

    marks = json.loads((ROOT / "req" / "marks.json").read_text())
    settings = json.loads((ROOT / "wrybill" / "wrybill.json").read_text())
    token = os.environ.get("PM3_TOKEN", "")
    if args.pm3 and not token:
        sys.exit("PM3_TOKEN is not set: pm3 needs a bearer token")

    reqs = []
    for slug in marks["requirements"]:
        item = f"urn:rdfproj:{marks['project']}:requirement:{slug}"
        doc = fetch(args.pm3, token, item) if args.pm3 else json.loads((pathlib.Path(args.from_dir) / f"{slug}.json").read_text())
        bindings = results(doc)
        if not bindings:
            sys.exit(f"pm3 has no requirement {item}")
        reqs.append(requirement(slug, bindings))

    known = {r["slug"] for r in reqs}
    all_marks = [{"part": m["part"], "req": m["req"], "path": m["path"]} for m in marks["parts"]] + page_marks(settings)
    unknown = sorted({s for m in all_marks for s in m["req"]} - known)
    if unknown:
        sys.exit(f"marks name requirements that req/marks.json does not list: {', '.join(unknown)}")
    surfaces = marks.get("surfaces", {})
    for r in reqs:
        if r["slug"] in surfaces:
            r["surface"] = surfaces[r["slug"]]
    unmarked = sorted(known - {s for m in all_marks for s in m["req"]} - set(surfaces))
    if unmarked:
        sys.exit(f"requirements with no mark on any screen and no surface in req/marks.json: {', '.join(unmarked)}")

    out = {
        "written": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "project": marks["project"],
        "source": "pm3",
        "requirements": reqs,
        "marks": all_marks,
    }
    pathlib.Path(args.out).write_text(json.dumps(out, indent=2) + "\n")
    print(f"Wrote {args.out}: {len(reqs)} requirements, {len(all_marks)} marks")


if __name__ == "__main__":
    main()
