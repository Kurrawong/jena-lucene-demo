# jena-lucene-demo

Demonstrations of the SHACL entity indexing and faceted search in [Kurrawong/jena](https://github.com/Kurrawong/jena), a fork of Apache Jena. This repository depends on the fork's published Docker images. The fork does not depend on this repository.

## Layout

| Directory | Contents |
| --- | --- |
| `infra/` | Bicep for the Azure VM that hosts the read-only example |
| `compose/` | The docker compose file and Caddy configuration, used on the VM and locally |
| `queries/raw/` | Example SPARQL queries with their values written in. [queries/README.md](queries/README.md) says how to load and test them |
| `queries/parameterised/` | The same kinds of query as sqlib parameterised queries |
| `index-config/` | A sqlib library that builds and validates a `text:shapes` index definition |
| `wrybill/` | The wrybill settings and mining search form that `just up` puts beside the wrybill build |
| `tutorial/` | From an index definition to a search page |

Each directory is filled by its own piece of work and may still be empty.

## Run the example locally

Requires Docker with the compose plugin, [`just`](https://github.com/casey/just), Python 3.10 or later, and, to build wrybill, Node 26, pnpm, and checkouts of [wrybill](https://github.com/recalcitrantsupplant/wrybill) and [sqlib](https://github.com/recalcitrantsupplant/sqlib) side by side, with sqlib's runtime packages built. `WRYBILL_DIR` and `SQLIB_DIR` give their paths when they are not beside this repository.

```bash
just up
```

`just up` builds wrybill at the commit named in the [justfile](justfile) into `compose/wrybill/`, skipping the build when that commit is already there, and copies [wrybill/wrybill.json](wrybill/wrybill.json) and [wrybill/mining-search.jsonld](wrybill/mining-search.jsonld) beside it. It then starts the stack with sqlib writable on 127.0.0.1, loads the two query libraries from `queries/`, the index-definition library from `index-config/` and a backend for the demo Fuseki, and restarts sqlib read-only, which also publishes the libraries' tools. It ends by checking that sqlib refuses a write and that Caddy refuses a SPARQL update, and prints the URLs:

| URL | Serves |
| --- | --- |
| http://localhost:8180/start/ | A page that links everything below, the example queries for each feature, and the fork's documentation. The Fuseki UI keeps `/` |
| http://localhost:8180/demo | The fork's faceted search app |
| http://localhost:8180/wrybill/search?scope=lucene | wrybill's Jena-Lucene search over the `instance` index, with the form from `wrybill/mining-search.jsonld`. The Commodity and Operator lists take their terms from the `reference` index. **Edit form** opens the designer |
| http://localhost:8180/mining/query | SPARQL query |
| http://localhost:8180/sqlib/ | sqlib, read-only; MCP at `/sqlib/mcp/luc`, `/sqlib/mcp/luc-raw` and `/sqlib/mcp/index-config` |

| Command | Does |
| --- | --- |
| `just test` | Runs every query in `queries/` and the index-config MCP calls (`demo`, `refusals`) against the running stack through Caddy, then the read-only checks |
| `just open` | Prints the URLs |
| `just down` | Stops the stack and keeps sqlib's volume |
| `just reset` | Stops the stack and deletes its volumes |

The fork's demo image is pinned to `sha-ff15690`, the first with sideways facet counts; `FUSEKI_IMAGE` changes it. Settings come from the environment or `compose/.env`; [compose/example.env](compose/example.env) lists them. The site is on port 8180 (`HTTP_PORT`, and `HTTPS_PORT` 8543), and while `up` runs the writable sqlib is on 127.0.0.1:3250 (`SQLIB_SEED_PORT`). `up` stops with the name of the setting when one of these ports is taken by something other than this stack. `DEMO_PROJECT` (default `jena-lucene-demo`) names the compose project, so a second stack with other ports can run beside the first. The containers run on CPUs 0 to 9 (`DEMO_CPUS`). [compose/README.md](compose/README.md) lists what each path serves and what is refused. [infra/README.md](infra/README.md) deploys the same stack to an Azure VM.

`just test` leaves out two index-config tests, `check-rules` and `export-test`, because they register a backend or a data graph in sqlib, which a read-only sqlib refuses; `export-test` also needs its own Fuseki. `just -f index-config/justfile all` runs `export-test` with index-config's own containers.

The index-config MCP tools at `/sqlib/mcp/index-config` work against the local stack: read-only sqlib refuses writes to its own libraries, queries and backends, and still runs updates on a backend whose store accepts them, here the library's Oxigraph store. `just test` empties that store. The hosted example leaves the index-config library out, so that nothing in it accepts a write: `just seed` in `infra/` loads only the two query libraries, and the start page leaves out the index-config row when the library is absent.

### Where each feature is shown

| Feature | wrybill | Example query in `queries/raw/` |
| --- | --- | --- |
| `luc:query` text search and ranking | Search box, Relevance | `01` |
| Field restriction | Default fields menu | `02` |
| CQL2-JSON filters | Ticked terms | `07`, `10` |
| Ranges | Year, Depth | `08`, `09` |
| Sorting | Relevance menu | `22` |
| Total hit count | Hit count | `25` |
| Offset paging | | `25` |
| Cursor paging | Pager, shown in its Search SPARQL drawer | `45` |
| `luc:facet` flat | Type, Status | `26` |
| Range facets | Year, Depth histograms | `29` |
| Hierarchical facets | State ▸ Commodity | `31`, `32` |
| Sideways counts | A ticked list keeps its other terms | `46` |
| `luc:match` | Matched fields on each card, with the search's words marked | `35` |
| `luc:nestedMatch` | | `38` |
| Reference-index search | Commodity and Operator lists, which list the terms of a scheme from the `reference` index; Browse (`/wrybill/browse`) shows the reference data itself | `47` |
| `luc:config` | Indexes | `40`, `42` |

The start page links each example query to sqlib's tool route, which returns its results. wrybill computes a list's sideways counts with one `luc:facet` call per list, so the counts on the page do not show which mode the server used; `46-facet-sideways.rq` runs both modes.
