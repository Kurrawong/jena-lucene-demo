# Example stack

`compose.yaml` runs three containers behind one Caddy site. The same file runs on the Azure VM from `infra/` and locally with `docker compose up` from this directory, which serves http://localhost:8080. Set `HTTP_PORT` when 8080 is taken; `example.env` lists every setting.

| Path | Served by | Notes |
| --- | --- | --- |
| `/start/` | Caddy, from `compose/start/` | Links to everything here and to the fork's documentation |
| `/demo` | `ghcr.io/kurrawong/fuseki-lucene-shacl-demo` | The fork's faceted search app |
| `/mining/query` | the same container | SPARQL query, including `luc:query` and `luc:facet` |
| `/` | the same container | Fuseki UI. `/$/**` is closed by the image's `shiro.ini` apart from `/$/ping`, `/$/server` and `/$/stats` |
| `/sqlib/` | `ghcr.io/recalcitrantsupplant/sqlib` | REST API, and MCP at `/sqlib/mcp` |
| `/wrybill/` | Caddy, from `compose/wrybill/` | Empty until `just up` at the repository root builds wrybill into `compose/wrybill/` |

## What is read-only, and how

- **Fuseki.** The demo image's `config.ttl` declares a query endpoint and no update, upload or graph-store endpoint, and keeps the dataset and index in memory, so a restart rebuilds both from the Turtle in the image. Caddy also answers 403 to `/<dataset>/update`, `/<dataset>/upload`, `/<dataset>/data` and any body of type `application/sparql-update`, in case a later image adds such an endpoint. A form-encoded `update=` body is left to Fuseki, which answers 400.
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
