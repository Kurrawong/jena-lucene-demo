# Example stack

`compose.yaml` runs three containers behind one Caddy site, after a one-shot `fuseki-load` container that loads the birds dataset. It runs locally with `docker compose up` from this directory, which serves http://localhost:8080. Set `HTTP_PORT` when 8080 is taken; `example.env` lists every setting.

| Path | Served by | Notes |
| --- | --- | --- |
| `/` | Caddy, from `compose/wrybill/` | The site: wrybill with the site's settings and pages from `wrybill/` in this repository. Every path not listed below is one of its pages, or its Not found page. Empty until `just up` at the repository root builds it |
| `/sqlib-ui/` | Caddy, from `compose/sqlib-ui/` | sqlib's web UI, built for this path by `just sqlib-ui`. It reads the API at `/sqlib` |
| `/sqlib/` | `ghcr.io/recalcitrantsupplant/sqlib` | REST API, and MCP at `/sqlib/mcp` |
| `/fuseki/` | `ghcr.io/kurrawong/fuseki-lucene-shacl-demo` | Fuseki UI |
| `/birds/sparql` | the same container | SPARQL query over the [birds dataset](https://github.com/recalcitrantsupplant/birds-dataset), including `luc:query` and `luc:facet` |
| `/$/` | the same container | Fuseki's admin API, closed by the image's `shiro.ini` apart from `/$/ping`, `/$/server` and `/$/stats` |
| `/dev/` | Caddy | 404, unless the stack runs in dev mode (`DEMO_DEV=1`, `just dev`): then the site's requirement page and `/dev/requirements.json` |

`/demo`, the image's search app, answers 404, `/start/` redirects to `/`, and `/search/design` redirects to `/search` with its query string.

## What is read-only, and how

- **Fuseki.** The birds release's `fuseki/config.ttl` declares query endpoints and no update, upload or graph-store endpoint. `fuseki-load` (`birds/load.sh`) loads the release that `just birds` unpacks into `birds/release/` into the `birds-db` volume, one named graph per file, and builds the two Lucene indexes; it skips the work when the volume already holds that release. Caddy also answers 403 to `/<dataset>/update`, `/<dataset>/upload`, `/<dataset>/data` and any body of type `application/sparql-update`, in case a later image adds such an endpoint. A form-encoded `update=` body is left to Fuseki, which answers 400.
- **Dev mode.** Caddy does not start with `DEMO_DEV=1` when `SITE_ADDRESS` is anything but `:80`, so a site with a domain name, such as the VM, cannot serve the dev pages.
- **sqlib.** `SQLIB_READ_ONLY=true` refuses every write to libraries, queries, backends and grants with 405, and still parses, validates and executes. `FEATURE_ETL`, `FEATURE_PLAYGROUND_ETL`, `FEATURE_ASSISTANT` and `FEATURE_OGC` are off. `SQLIB_CORS_ORIGINS` is `WRYBILL_ORIGIN`, the origin that wrybill is served from.

## Loading a sqlib library

`just up` at the repository root loads every library in this repository this way. A read-only sqlib cannot be given a library through its API, and sqlib has no startup import. `compose.seed.yaml` runs sqlib writable on `127.0.0.1:3000` only (`SQLIB_SEED_PORT` changes the port), so a library can be loaded into the `sqlib-storage` volume:

```bash
docker compose -f compose.yaml -f compose.seed.yaml up -d sqlib
```

Load the library through http://127.0.0.1:3000, then return to read-only:

```bash
docker compose up -d sqlib
```

The volume starts empty. `compose.cpus.yaml` pins the three containers to `DEMO_CPUS` (default `0-9`); the root justfile adds it, and the VM does not use it.
