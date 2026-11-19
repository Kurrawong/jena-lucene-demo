# Index builder: design

The index builder is the start of the site's Index configuration page. It builds a `text:TextIndexShacl` definition for the Kurrawong/jena fork from the data that will be indexed: it lists the classes in a sample, profiles each class's properties on request, and lets the reader choose which classes become shapes, which properties or paths feed which fields, and what type each field has. The result is a whole Fuseki configuration file, `config.ttl`, that `fuseki-server --config` runs.

The code is generic and lives in wrybill (`packages/core/src/indexconfig/` and `packages/app/src/index-builder.ts`, route `/index-builder`). This repository supplies the index-config library that edits and checks the definition, as a sqlib export bundle, and the site's settings that point wrybill at it.

Owner decisions of 2026-11-19 that shape it (pm3 project `jena-facet`): no server holds a reader's index definition; the export is the whole assembler file; validators are SPARQL only; a new index defaults to TDB2 and a Lucene directory on disk, with the IRI `urn:index:<slug>`; only existing vocabulary is used.

## Data source

The builder profiles the source open in wrybill, whatever its kind: Turtle loaded into the page from the Open page (paste, file or URL), or a SPARQL endpoint the browser queries directly. On the demo site the default source is the site's own endpoint, `/mining/query`, which holds the mining sample. Nothing about the source or the definition is sent to a server other than the profiling queries themselves, which go to the source.

## Queries

### Profiling

Three SELECT queries in wrybill's own library (`packages/core/src/sparql/queries.ts`), run by name through the source's runner. Every value is a `VALUES ?x { UNDEF }` or `LIMIT 000n` parameter. Labels for classes, properties and example instances come from the label cache, not from the queries.

| Query | Parameters | Returns | When it runs |
| --- | --- | --- | --- |
| `wrybill-profile-classes` | `LIMIT 0001` (classes, default 200) | One row per class: `?class`, `?instances`, `?example` (one instance) | When the page opens |
| `wrybill-profile-properties` | `?class`, `LIMIT 0001` (instances sampled, default 1,000) | One row per property used by the sampled instances: subjects that have it, values, IRI, literal and blank-node values, distinct values, datatypes, average and longest literal length, and three sample values | When a class card is expanded |
| `wrybill-profile-next` | `?class`, `?property`, `LIMIT 0001` | The same columns for the properties of the values reached through `?property` from sampled instances: the second step of a path | When a property's step button is pressed |

The share shown for a property is subjects that have it divided by the instances sampled, labelled "of N sampled". The sample is the first N instances the source returns, without ordering, because ordering a large class to pick a random sample costs more than the profile itself.

### Definition

The definition is edited only by the index-config library's parameterised updates and checked only by its `check-*` queries, run in the page by `@sparql-query-lib/runtime` over an Oxigraph store (`@sparql-query-lib/runtime-oxigraph`). The library is exported with its updates (`sqlib export --updates`, from recalcitrantsupplant/sqlib#232) to [`index-config/bundle.json`](../index-config/bundle.json), which `just -f index-config/justfile bundle` rebuilds and the site serves beside wrybill.

| Builder action | Library call |
| --- | --- |
| New index (name, Lucene directory, TDB2 directory, service name) | `put-index`, then `export-assembler` once, whose service and dataset triples are added to the store |
| Index a class | `add-shape` |
| Skip an indexed class | `remove-shape` |
| Tick a property, or add a path, with a field | `put-field` when the field is new, then `bind-field` |
| Untick | `unbind-field` |
| Change a field's type or flags | **Edit** in the field view opens the field editor of the earlier index-config form, shared by both; **Save field** runs `put-field` with the flags that differ from the fork's defaults; a field marked "not editable here" cannot be changed, because `put-field` would replace its analyzer without the analyzer's settings |
| Delete a field no shape uses | `remove-field` |
| Checks | every `check-*` query, each with no `?index` argument |

An update whose checks refuse its arguments writes nothing. The runtime returns no refusal reason, so the builder compares the store's size before and after and shows "Not applied".

## One page

The Index configuration link opens the builder at `/index-builder`. The earlier form at `/index-config`, which ran the index-config tools on the sqlib server, is no longer a page of the site: Caddy redirects its address to the builder, and the builder's field view uses its field editor.

## Views

| View | Contents |
| --- | --- |
| Classes (default) | One card per class in a single column: label, IRI, instance count, example instance, and Index / Skip. Expanding a card profiles it and lists its properties with their share, kind and suggested field type. An indexed class's properties can be ticked to bind a field, and a path can be added. |
| Fields | One row per field: name, type, flags, and the shapes and paths that feed it. |

`view=fields` in the address selects the field view. A strip above both views shows the checks (pass, or the breaches with their rule), Download `config.ttl`, Upload, and New.

### Suggested field types

Each property gets a suggested field, shown as the default in its picker with the reason in a tooltip. The rules, first match wins, read the sampled values:

| Values | Suggestion | Reason shown |
| --- | --- | --- |
| Mostly IRIs | `KeywordField`, facetable | IRI values |
| `geo:wktLiteral` | `LatLonField` | WKT geometry |
| `xsd:date`, `xsd:dateTime`, `xsd:gYear` | `TemporalField`, sortable, with literal metadata (required) | Dates |
| `xsd:integer` and its subtypes | `LongField`, sortable | Integers |
| `xsd:decimal`, `xsd:double`, `xsd:float` | `DoubleField`, sortable | Decimal numbers |
| Strings with at most 30 distinct values, repeated across instances | `KeywordField`, facetable | Few distinct values |
| Strings with no spaces, containing a digit, averaging 30 characters or fewer, mostly distinct | `TextField` with `text:EdgeNGramAnalyzer` | Identifier-like |
| Strings averaging over 40 characters | `TextField`, default search | Long text |
| Other strings | `TextField`, default search | Short text |

A property with more values than instances in the sample is also `idx:multiValued`: without it the fork indexes only the first value, and logs a warning for each entity. Building against the mining sample showed this on `ex:commodity`, where sites have several commodities: the Copper facet counted 11 sites without the flag and 23 with it.

The rules follow the fork's guidance in `docs/03-configuration.md` ("Choosing an Analyzer for a TEXT Field"): edge n-grams for identifiers typed from memory, keywords with facets for closed vocabularies, plain text for words.

## State model

| State | Where it lives |
| --- | --- |
| The definition, with the configuration around it | An Oxigraph store in a Web Worker, so its updates and the checks run off the page's main thread; after every change the page reads it once into a snapshot that every view draws from, and saves its N-Triples and the prefixes in local storage (`wrybill.index-builder`), reloaded on the next visit |
| Profiles | Memory only, per source and class; discarded when the source changes |
| Expanded cards, the field view | The address (`open=`, `view=`) |
| Labels | The label cache's browser cache |

The definition is independent of the source: changing the source keeps the definition and re-profiles.

## Round trip

Upload replaces the store with a `config.ttl`. The rules:

1. Every triple of the file is kept. Triples the builder reads are the index's settings and shapes list, each shape's target classes and occurrences, each occurrence's field, path and self flag, and each field's `idx:` properties. Anything else on those resources, such as `idx:nested`, `idx:facetHierarchy` or an analyzer's settings, is shown on its card or field as "not editable here", and is written back unchanged.
2. The server, service, dataset and security triples are not edited; they are written back as read.
3. Blank nodes that the builder addresses by parameter (indexes, shapes and fields) are given IRIs `urn:wrybill:bnode:<n>` on import, because a sqlib argument cannot be a blank node. Other blank nodes (occurrences, paths, list cells, analyzers, the service) stay blank: the library's `unbind-field` and `remove-shape` find occurrences and path nodes with `isBlank`. On export the `urn:wrybill:bnode:` IRIs become blank nodes again, and a blank node used once is written in place as `[ … ]`, a list as `( … )`.
4. Relative IRIs such as `<#index>` are resolved against a fixed base on import and written relative again on export.

A test in wrybill (`test/index-builder.test.ts`) imports a configuration written from the examples in the fork's `docs/03-configuration.md` (a dataset wrapper, the Example section's index, fields and shape, and a nested block from Pattern 1) and checks that the export parses to an isomorphic graph.

## What was checked

On 2026-11-19, against the mining sample on the demo's Fuseki (209 reports, 207 boreholes, 117 sites): an index named Mining, a shape for `ex:Site` with `commodity` (keyword, facetable, multi-valued) and `label` (text, default search), and a shape for `ex:MiningReport` with the same `label` and `authoredByName` on the path `ex:authoredBy / ex:name` (keyword, facetable). The checks passed. The downloaded `config.ttl` started `ghcr.io/kurrawong/fuseki-lucene-shacl:latest` (revision 3928057) with `--config` alone, the sample loaded through the service's `data` endpoint was indexed, a `luc:query` for "copper" on `label` returned 20 reports, and `luc:facet` counted `commodity` and `authoredByName`.

## Limits

- A path has at most three steps, the limit of `bind-field`. The step button adds a second step from the profile; a third step is typed.
- The service name, TDB2 location and Lucene directory are set when the index is created. Changing them later means editing the downloaded file.
- While a change runs the page shows Working… and takes no other edit. The index box keeps one height before and after Create, so the class cards do not move.
- One index per configuration.
- sqlib#232 is not merged. `just up` builds wrybill against the sqlib checkout at `SQLIB_DIR`, which must have that branch's runtime packages built until it merges; the bundle was exported by that branch.

## Open questions

- Should the sample be random rather than the first N instances, at the cost of an ORDER BY over the class?
- Should Skip on an indexed class ask before it removes the shape and its bindings?
- Should the builder offer `idx:nested` blocks, or leave them "not editable here" until the form from the site's Index configuration page can edit them?
- When the LLM assistant arrives, it fills the same cards: should its suggestions replace the rule-based ones, or appear beside them?
