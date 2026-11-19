# index-config

A [sqlib](https://github.com/recalcitrantsupplant/sqlib) library that builds a SHACL-mode index definition (`text:TextIndexShacl` with `text:shapes`) for the [Kurrawong/jena](https://github.com/Kurrawong/jena) fork, checks it against the rules the fork's assembler enforces when Fuseki loads it, and exports it as assembler RDF. sqlib publishes each query as a tool at `/mcp/index-config` (MCP) and `/tools/index-config/{name}` (HTTP), so an MCP client or a form can build a definition with tool calls alone.

## Prerequisites

- Docker with the compose plugin, able to pull `ghcr.io/recalcitrantsupplant/sqlib:latest` and `ghcr.io/kurrawong/fuseki-lucene-shacl:latest`
- [`just`](https://github.com/casey/just) and Python 3 (standard library only)
- Free local ports 3240 (sqlib), 3242 and 3243 (Fuseki in the tests)

## Build a definition through MCP

From this directory:

```bash
just all
```

`just all` runs these recipes in order:

1. `reset` removes any earlier containers and the stored library.
2. `load` starts sqlib, loads [`library.json`](library.json) with [`scripts/load_library.py`](scripts/load_library.py), and restarts sqlib, which publishes tools only at startup.
3. `demo` runs the MCP tool calls in [`examples/books.calls.json`](examples/books.calls.json): one index, one shape for `ex:Book`, a `title` text field on `rdfs:label`, and an `authorName` facetable keyword field on the sequence path `( ex:author ex:name )`, then exports the definition and the whole Fuseki configuration. The export is written to `test/out/books.ttl`; [`examples/books.export.ttl`](examples/books.export.ttl) is a copy from one run.
4. `refusals` runs [`examples/refusals.calls.json`](examples/refusals.calls.json): one call for each reason a tool refuses, then edits that use every tool on a second index.
5. `export-test` starts the fork's Fuseki on `test/out/books.ttl` with [`test/sample-books.ttl`](test/sample-books.ttl), then runs a search, a keyword filter and a facet count through sqlib.

Loading also stores each tool's first call in [`examples/books.calls.json`](examples/books.calls.json) as the query's browser-default argument set, which the demo site's Index configuration page fills its forms with.

`load-library` loads `library.json` into the sqlib at `sqlib` without starting or restarting it, and `clear-definitions` empties the library's store; `just up` and `just test` at the repository root use them, with `demo` and `refusals`, against the compose stack.

To connect an MCP client, run `just load` and point the client at `http://localhost:3240/mcp/index-config`. Auth is disabled in [`compose.yaml`](compose.yaml), so use it only on your own machine.

## Tools

| Tool | Does |
| --- | --- |
| `put-index` | Creates an index, or replaces its `text:directory`, `text:indexId` and `text:storeValues` |
| `add-shape` | Creates a shape with one `sh:targetClass` and appends it to the index's `text:shapes` list |
| `add-target-class` | Adds a further `sh:targetClass` to a shape |
| `put-field` | Creates a field, or replaces all its `idx:` properties |
| `bind-field` | Adds an occurrence: the field fed from a path of one to three steps, or from the focus node (`idx:self`) |
| `unbind-field` | Removes a field's occurrences from a shape |
| `remove-field` | Deletes a field that no shape binds |
| `remove-shape` | Removes a shape from its index and deletes it with its occurrences |
| `check-definition` | Returns one row for each breach of an assembler rule |
| `export-definition` | Returns the index, shapes, occurrences and fields as RDF |
| `export-assembler` | Returns a whole Fuseki configuration for the index, to run with `fuseki-server --config`: the server, a service with query, update and Graph Store endpoints, a `text:TextDataset` over a TDB2 database (`location`) or an in-memory dataset (optionally loading `dataFile`), and the definition |

The tool descriptions and the message for each refusal are in [`library.json`](library.json). Each query in [`queries/`](queries/) is a sqlib parameterised query, and every value it takes is a `VALUES ?x { UNDEF }` parameter.

## Rules

[`queries/check-definition.rq`](queries/check-definition.rq) reports 24 rules, each read from `ShaclIndexAssembler`, `ShaclIndexMapping`, `ShaclTextIndexAssembler` or `TextDatasetAssembler` in the fork. The updates refuse input that would break the rules within their reach, with sqlib's `FILTER(?ok)` refusal form. Two tests cover the rules:

```bash
just check-rules
just agreement
```

`check-rules` loads every definition in [`test/breaches.py`](test/breaches.py), each breaking one rule, and expects `check-definition` to report exactly that rule. `agreement` starts the fork's Fuseki on each of those definitions alone and expects it to refuse with the assembler's message.

## Limits

- A path has at most three predicate steps, each of which may be inverse. The length of a sequence path is part of the query text, so it cannot be a parameter; [`queries/bind-field.rq`](queries/bind-field.rq) says so in a comment.
- `sh:alternativePath` is not offered. Binding a field once for each alternative feeds it from every path.
- An analyzer is written as a resource of the given class with no settings, so `text:tokenized`, `text:minGram` and `text:maxGram` cannot be set.
- The tools do not write `idx:nested`, `idx:facetHierarchy`, `idx:externalSource`, `idx:docIdField`, `text:analyzer` on the index, or value constraints other than `sh:class`, `sh:datatype` and `sh:nodeKind`. `check-definition` still checks the nested occurrences it can reach.
- `remove-field` and `remove-shape` keep field definitions that other shapes use; there is no tool that deletes an index.
