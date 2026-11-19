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
| `tutorial/` | From an index definition to a search page |

Each directory is filled by its own piece of work and may still be empty.

## Run the example locally

Requires Docker with the compose plugin. From `compose/`:

```bash
docker compose up
```

The site is at http://localhost:8080: the search app at `/demo`, the Fuseki UI at `/`, SPARQL query at `/mining/query`, and sqlib at `/sqlib/`. [compose/README.md](compose/README.md) lists what each path serves and what is refused. [infra/README.md](infra/README.md) deploys the same stack to an Azure VM.
