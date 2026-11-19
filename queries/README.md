# Search query libraries

Two [sqlib](https://github.com/recalcitrantsupplant/sqlib) query libraries for the SHACL entity search in [Kurrawong/jena](https://github.com/Kurrawong/jena), and a test that runs every query against the fork's demo image.

| Directory | sqlib slug | Contents |
| --- | --- | --- |
| `raw/` | `luc-raw` | 47 queries with their values written in, one feature each |
| `parameterised/` | `luc` | 26 queries in which every value is a sqlib parameter; `tools.json` types each parameter and gives the example arguments the test uses |
| `scripts/sqlib_libraries.py` | | Loads both libraries into sqlib, and runs and times every query |

The queries cover `luc:query` (text, field restriction, Lucene syntax, CQL2-JSON filters, spatial filters, sorting, offset and cursor paging, `?totalHits` and `?rank`), `luc:facet` (flat, range, hierarchical and nested-hierarchy facets, sideways and drill-down counts), `luc:match`, `luc:nestedMatch`, `luc:fields`, `luc:config` and `luc:stats`. The first comment in each `.rq` file says what it shows. The fork's property functions are described in its SPARQL API reference, `docs/02-sparql-api.md` in the fork.

## Run it

You need Docker, [`just`](https://github.com/casey/just) and Python 3.10 or later. Ports 3231 and 3232 on 127.0.0.1 must be free; `FUSEKI_PORT` and `SQLIB_PORT` change them.

```bash
just -f queries/justfile
```

This starts `ghcr.io/kurrawong/fuseki-lucene-shacl-demo:latest` and `ghcr.io/recalcitrantsupplant/sqlib:latest` on CPUs 0 to 9, loads both libraries, restarts sqlib so that it publishes them, and runs every query. The test prints each query's row count and its median time over five runs through sqlib's `POST /execute`, through the published tool at `GET /tools/{slug}/{name}`, and, for raw queries, sent straight to Fuseki. It fails when a query errors or returns no rows.

`load` also stores each parameterised query's example arguments from `tools.json` in sqlib, as an argument set that is the query's browser default, so a form on the query, such as the demo site's query page, starts with them. A query whose stored set already holds those values keeps it.

After a run, the published queries are MCP tools at `http://127.0.0.1:3232/mcp/luc` and `http://127.0.0.1:3232/mcp/luc-raw`. `just -f queries/justfile down` removes the containers and sqlib's volume. The other recipes (`up`, `load`, `publish`, `test`) run one step each. To load the libraries into another sqlib server, run `scripts/sqlib_libraries.py load --sqlib <url> --endpoint <SPARQL endpoint as that server reaches it>`, then restart that server. The recipes take the same URLs as the variables `sqlib_url`, `backend_endpoint` and `endpoint`, which `just up` and `just test` at the repository root set to target the compose stack.

The demo dataset has 533 entities, so the times show the overhead of each kind of query on a small index, not how it scales.

## How values reach the property functions

The `luc:` property functions take their arguments as a list, and each argument in a parameterised query is a variable bound by a `VALUES ?x { UNDEF }` parameter. In each of these queries Jena evaluates the `VALUES` clauses, `BIND`s and subqueries that come before the property function first, so the function receives bound values; the test confirms this for every query.

The CQL2-JSON filters, sort specs and facet lists are built in the query from typed parameters with `CONCAT`. String values pass through two `REPLACE`s that escape `\` and `"`; IRIs, numbers and dates are inserted with `STR`, after a cast for numbers and dates. A list parameter, such as several states, is folded into a JSON array by a subquery with `GROUP_CONCAT`. `search-with-filter.rq` and `facet-counts.rq` instead take a whole CQL2-JSON filter as one string parameter.

Each named query fixes its fields, operators and sort in the query text, as a triple pattern fixes its predicate; the caller supplies the values. These are written in:

- the open ends of `range-facet.rq`'s first and last buckets, as JSON `null`. A parameter cannot carry a JSON null, so a closed first or last bucket needs another query.
- the argument keywords `"default"` (the default search fields), `""` (no filter or sort) and `"*"` (match every entity), where a query has no text or filter input.
- the sort of `published-between.rq` (newest first) and `deeper-than.rq` (shallowest first).

`search-page.rq` wraps its `UNION` in `LATERAL`. Without it Jena evaluates the branches with the parameters unbound, and `luc:query` refuses an unbound index selector.

None of the queries reads `rdfs:label`. A page that shows these results takes labels for the returned IRIs from the label cache (`@rdf-label-cache/client`).

## Not covered

- `luc:match` returning a typed or language-tagged literal. Every field that has such values is `idx:stored false` on the demo image, so `37-match-unstored-field.rq` shows the unbound `?value` instead.
- `luc:nestedMatch` over the assay records of the fork's own demo queries. The demo image has no `analyte` field, so `38-nested-match-records.rq` uses qualified attributions.
