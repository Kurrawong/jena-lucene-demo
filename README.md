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
