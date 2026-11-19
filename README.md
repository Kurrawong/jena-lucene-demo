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
| http://localhost:8080/demo | The fork's faceted search app |
| http://localhost:8080/wrybill/ | wrybill's Jena-Lucene search over the mining data, with the form from `wrybill/mining-search.jsonld`; **Edit form** opens its designer |
| http://localhost:8080/mining/query | SPARQL query |
| http://localhost:8080/sqlib/ | sqlib, read-only; MCP at `/sqlib/mcp/luc`, `/sqlib/mcp/luc-raw` and `/sqlib/mcp/index-config` |

| Command | Does |
| --- | --- |
| `just test` | Runs every query in `queries/` and the index-config MCP calls (`demo`, `refusals`) against the running stack through Caddy, then the read-only checks |
| `just open` | Prints the URLs |
| `just down` | Stops the stack and keeps sqlib's volume |
| `just reset` | Stops the stack and deletes its volumes |

Settings come from the environment or `compose/.env`; [compose/example.env](compose/example.env) lists them. `HTTP_PORT` moves the site off 8080, and `SQLIB_SEED_PORT` moves the writable sqlib off 3000 while `up` runs. The containers run on CPUs 0 to 9 (`DEMO_CPUS`). [compose/README.md](compose/README.md) lists what each path serves and what is refused. [infra/README.md](infra/README.md) deploys the same stack to an Azure VM.

`just test` leaves out two index-config tests, `check-rules` and `export-test`, because they register a backend or a data graph in sqlib, which a read-only sqlib refuses; `export-test` also needs its own Fuseki. `just -f index-config/justfile all` runs `export-test` with index-config's own containers. The index-config tools write to an Oxigraph store held by sqlib, which a read-only sqlib still updates, so visitors to the stack share one store of index definitions.
