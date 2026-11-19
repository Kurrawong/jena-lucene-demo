# Search query libraries

Two [sqlib](https://github.com/recalcitrantsupplant/sqlib) query libraries for the SHACL entity search in [Kurrawong/jena](https://github.com/Kurrawong/jena), and a test that runs every query against the fork's demo image.

| Directory | sqlib slug | Contents |
| --- | --- | --- |
| `raw/` | `luc-raw` | 47 queries with their values written in, one feature each; `tools.json` describes each |
| `parameterised/` | `luc` | 17 queries in which every value is a sqlib parameter; `tools.json` describes each, types its parameters and gives the example arguments the test uses |
| `scripts/sqlib_libraries.py` | | Loads both libraries into sqlib, and runs and times every query |

The queries cover `luc:query` (text, field restriction, Lucene syntax, CQL2-JSON filters, spatial filters, sorting, offset and cursor paging, `?totalHits` and `?rank`), `luc:facet` (flat, range, hierarchical and nested-hierarchy facets, sideways and drill-down counts), `luc:match`, `luc:nestedMatch`, `luc:fields`, `luc:config` and `luc:stats`. Each query's description, which says what it shows, is in its directory's `tools.json`; `load` stores it as the query's sqlib description and the tool's description. The query text has no prose. Each argument of a `luc:` property function, and each variable of a subject list with several, is on its own line with a label naming it from the API reference. The fork's property functions are described in its SPARQL API reference, `docs/02-sparql-api.md` in the fork.

## Run it

You need Docker, [`just`](https://github.com/casey/just) and Python 3.10 or later. Ports 3231 and 3232 on 127.0.0.1 must be free; `FUSEKI_PORT` and `SQLIB_PORT` change them.

```bash
just -f queries/justfile
```

This starts `ghcr.io/kurrawong/fuseki-lucene-shacl-demo:latest` and `ghcr.io/recalcitrantsupplant/sqlib:latest` on CPUs 0 to 9, loads both libraries, restarts sqlib so that it publishes them, and runs every query. The test prints each query's row count and its median time over five runs through sqlib's `POST /execute`, through the published tool at `GET /tools/{slug}/{name}`, and, for raw queries, sent straight to Fuseki. It fails when a query errors or returns no rows.

After a run, the published queries are MCP tools at `http://127.0.0.1:3232/mcp/luc` and `http://127.0.0.1:3232/mcp/luc-raw`. `just -f queries/justfile down` removes the containers and sqlib's volume. The other recipes (`up`, `load`, `publish`, `test`) run one step each. To load the libraries into another sqlib server, run `scripts/sqlib_libraries.py load --sqlib <url> --endpoint <SPARQL endpoint as that server reaches it>`, then restart that server. The recipes take the same URLs as the variables `sqlib_url`, `backend_endpoint` and `endpoint`, which `just up` and `just test` at the repository root set to target the compose stack.

The demo dataset has 533 entities, so the times show the overhead of each kind of query on a small index, not how it scales.

## How values reach the property functions

The `luc:` property functions take their arguments as a list, and each argument in a parameterised query is a variable bound by a `VALUES ?x { UNDEF }` parameter. In each of these queries Jena evaluates the `VALUES` clauses, `BIND`s and subqueries that come before the property function first, so the function receives bound values; the test confirms this for every query.

A CQL2-JSON filter is one string parameter, `?filter`, which the caller builds with a JSON library and the query passes to `luc:query` or `luc:facet` unchanged. The queries do not build filters themselves: SPARQL has no function that escapes a string for JSON, so a filter assembled in SPARQL with `CONCAT` and `REPLACE` gives invalid JSON for a value containing a newline or another control character. `tools.json` gives each query one example filter, and `search-with-filter.rq` has a test case whose filter value contains a newline, a quote and a backslash. The raw library writes each filter shape out in full: equality, `in`, ranges, `between`, `and`/`or`/`not`, `like`, `text_query`, same-child nested clauses and the spatial operators.

Field lists and range-facet boundaries are still built in the query, from IRIs and numbers inserted with `STR`; a list parameter is folded into a JSON array by a subquery with `GROUP_CONCAT`. `sorted-page.rq` and `sorted-by-identifier.rq` build their sort spec, and `hierarchy-facet.rq` its facet list, from typed parameters; `?order` becomes `desc` or `asc` and is never copied. Two strings are copied into JSON, the identifier type in `sorted-by-identifier.rq` and the dimension name in `hierarchy-facet.rq`: each has `\` and `"` escaped, and a value containing a control character is refused with a query error.

These are written into the query text:

- the open ends of `range-facet.rq`'s first and last buckets, as JSON `null`. A parameter cannot carry a JSON null, so a closed first or last bucket needs another query.
- the argument keywords `"default"` (the default search fields), `""` (no filter or sort), `"*"` (match every entity) and `"drilldown"`, where a query has no input for them.
- the fields each named query sorts or counts on, such as `identifierValueExact` in `sorted-by-identifier.rq`.

`search-page.rq` wraps its `UNION` in `LATERAL`. Without it Jena evaluates the branches with the parameters unbound, and `luc:query` refuses an unbound index selector.

None of the queries reads `rdfs:label`. A page that shows these results takes labels for the returned IRIs from the label cache (`@rdf-label-cache/client`).

## Not covered

- `luc:match` returning a typed or language-tagged literal. Every field that has such values is `idx:stored false` on the demo image, so `37-match-unstored-field.rq` shows the unbound `?value` instead.
- `luc:nestedMatch` over the assay records of the fork's own demo queries. The demo image has no `analyte` field, so `38-nested-match-records.rq` uses qualified attributions.
