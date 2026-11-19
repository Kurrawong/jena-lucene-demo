# The whole example on this machine: the compose stack in compose/, sqlib loaded with the
# query libraries in queries/ and the index-definition library in index-config/, and
# wrybill at /wrybill/ with the mining search design in wrybill/.
#
#   just up      build wrybill if needed, start the stack, load sqlib, return it to read-only
#   just test    run the query and index-config tests against the running stack
#   just open    print the URLs
#   just down    stop the stack, keeping sqlib's volume
#   just reset   stop the stack and delete its volumes
#
# Settings come from the environment, then from compose/.env (see compose/example.env).
# Scripts run under taskset and nice, and compose/compose.cpus.yaml pins the containers,
# so a run leaves the rest of the machine usable.

set shell := ["bash", "-euo", "pipefail", "-c"]
set dotenv-load
set dotenv-path := "compose/.env"

# Host ports. The defaults avoid 8080, 8443 and 3000, which other local servers often hold;
# `up` checks each before starting.
export HTTP_PORT := env("HTTP_PORT", "8180")
export HTTPS_PORT := env("HTTPS_PORT", "8543")
site := "http://localhost:" + HTTP_PORT
export WRYBILL_ORIGIN := env("WRYBILL_ORIGIN", site)
# Where the writable sqlib listens on 127.0.0.1 while `up` loads it.
export SQLIB_SEED_PORT := env("SQLIB_SEED_PORT", "3250")
seed_sqlib := "http://127.0.0.1:" + SQLIB_SEED_PORT
export DEMO_CPUS := env("DEMO_CPUS", "0-9")
# The fork's demo image, pinned: revision ff15690 is the first with sideways facet counts.
export FUSEKI_IMAGE := env("FUSEKI_IMAGE", "ghcr.io/kurrawong/fuseki-lucene-shacl-demo:sha-ff15690")
run := "taskset -c " + DEMO_CPUS + " nice -n 10"

# The compose project's name. Another name, with other ports, runs a second stack beside this one.
project := env("DEMO_PROJECT", "jena-lucene-demo")
compose := "docker compose -p " + project + " --project-directory compose -f compose/compose.yaml -f compose/compose.cpus.yaml"
seed := compose + " -f compose/compose.seed.yaml"

# wrybill is built from a local checkout at this commit: wrybill#4 (base path, wrybill.json,
# Lucene page fixes), #5 (cursor paging), #6 (shareable addresses, labelled hierarchy,
# highlighting, `nav`, `lucene.fixed`, `lucene.pageSize`), #7 (Browse on narrow windows, no
# favicon request), #8 (sideways counts from luc:facet, in one call) and #9 (value sources:
# Instance data, Reference data, SPARQL query), stacked in that order. Its build links a sqlib
# checkout beside it for @sparql-query-lib/runtime.
wrybill_rev := "d3b392d068c35ce65bf880995c205375172ac220"
wrybill_dir := env("WRYBILL_DIR", parent_directory(justfile_directory()) / "wrybill")
sqlib_dir := env("SQLIB_DIR", parent_directory(wrybill_dir) / "sqlib")
build := justfile_directory() / ".build"

default:
    @just --list

# Build wrybill if needed, start the stack, load sqlib's libraries, then return sqlib to read-only.
[no-exit-message]
up: wrybill
    @just _port HTTP_PORT {{HTTP_PORT}}
    @just _port HTTPS_PORT {{HTTPS_PORT}}
    @just _port SQLIB_SEED_PORT {{SQLIB_SEED_PORT}}
    {{seed}} up -d
    just _wait '{{site}}/$/ping'
    just _wait '{{seed_sqlib}}/health'
    {{run}} just -f queries/justfile sqlib_url={{seed_sqlib}} backend_endpoint=http://fuseki:3030/mining/query load
    {{run}} just -f index-config/justfile sqlib={{seed_sqlib}} load-library
    @echo "Returning sqlib to read-only; its restart publishes the libraries' tools."
    {{compose}} up -d
    just _wait '{{site}}/sqlib/health'
    just _check-read-only
    @just open

# Run the query and index-config tests against the running stack, through Caddy.
test:
    just -f queries/justfile sqlib_url={{site}}/sqlib endpoint={{site}}/mining/query test
    just -f index-config/justfile sqlib={{site}}/sqlib clear-definitions demo refusals
    just _check-read-only

# Print the URLs the stack serves.
open:
    @echo "Start page     {{site}}/start/"
    @echo "Search app     {{site}}/demo"
    @echo "wrybill        {{site}}/wrybill/"
    @echo "SPARQL         {{site}}/mining/query"
    @echo "Fuseki UI      {{site}}/"
    @echo "sqlib API      {{site}}/sqlib/"
    @echo "MCP            {{site}}/sqlib/mcp/luc  {{site}}/sqlib/mcp/luc-raw  {{site}}/sqlib/mcp/index-config"

# Stop the stack. sqlib's volume, with the loaded libraries, is kept.
down:
    {{compose}} down

# Stop the stack and delete its volumes, so the next `up` loads sqlib from nothing.
reset:
    {{compose}} down -v

# Build wrybill at wrybill_rev into compose/wrybill/ and add the mining design. Skips the build when that commit is already there.
wrybill:
    #!/usr/bin/env bash
    set -euo pipefail
    out=compose/wrybill
    if [ "$(cat "$out/.rev" 2>/dev/null)" != "{{wrybill_rev}}" ] || [ ! -f "$out/index.html" ]; then
      if [ ! -d "{{sqlib_dir}}/packages/runtime/dist" ] || [ ! -d "{{sqlib_dir}}/packages/runtime-oxigraph/dist" ]; then
        echo "wrybill needs a sqlib checkout with its runtime packages built, at {{sqlib_dir}} (set SQLIB_DIR):" >&2
        echo "  pnpm --filter @sparql-query-lib/runtime --filter @sparql-query-lib/runtime-oxigraph build" >&2
        exit 1
      fi
      echo "Building wrybill {{wrybill_rev}} from {{wrybill_dir}}"
      rm -rf "{{build}}/wrybill" "{{build}}/dist"
      mkdir -p "{{build}}"
      git clone --quiet --no-checkout "{{wrybill_dir}}" "{{build}}/wrybill"
      git -C "{{build}}/wrybill" checkout --quiet "{{wrybill_rev}}"
      # wrybill's pnpm-workspace.yaml links ../sqlib.
      ln -sfn "{{sqlib_dir}}" "{{build}}/sqlib"
      cd "{{build}}/wrybill"
      {{run}} pnpm install --frozen-lockfile --reporter=silent
      cd packages/app
      {{run}} pnpm exec vite build --base /wrybill/ --outDir "{{build}}/dist" --emptyOutDir --logLevel error
      cd "{{justfile_directory()}}"
      find "$out" -mindepth 1 ! -name .gitkeep -delete
      cp -r "{{build}}/dist/." "$out/"
      echo "{{wrybill_rev}}" > "$out/.rev"
    fi
    cp wrybill/wrybill.json wrybill/mining-search.jsonld "$out/"

# Expect sqlib to refuse a write, and Caddy to refuse a SPARQL update.
_check-read-only:
    #!/usr/bin/env bash
    set -euo pipefail
    code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{"name":"x"}' '{{site}}/sqlib/libraries')
    [ "$code" = 405 ] || { echo "sqlib accepted or failed a write with HTTP $code; expected 405" >&2; exit 1; }
    code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/sparql-update' -d 'CLEAR ALL' '{{site}}/mining/update')
    [ "$code" = 403 ] || { echo "Caddy answered HTTP $code to a SPARQL update; expected 403" >&2; exit 1; }
    echo "Read-only: sqlib refused a write (405), Caddy refused a SPARQL update (403)."

# Fail with the setting's name when a port is taken by anything but this stack.
[no-exit-message]
_port name port:
    #!/usr/bin/env bash
    set -euo pipefail
    if docker ps --filter label=com.docker.compose.project={{project}} --format '{{{{.Ports}}' | grep -q ":{{port}}->"; then exit 0; fi
    if (exec 3<>/dev/tcp/127.0.0.1/{{port}}) 2>/dev/null; then
      echo "Port {{port}} is in use. Set {{name}} to a free port, for example: {{name}}=$(( {{port}} + 1 )) just up" >&2
      exit 1
    fi

_wait url:
    @for i in $(seq 1 90); do curl -sf -o /dev/null '{{url}}' && exit 0; sleep 2; done; echo "timed out waiting for {{url}}" >&2; exit 1
