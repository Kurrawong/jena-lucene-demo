# The whole example on this machine: the compose stack in compose/, sqlib loaded with the
# query libraries in queries/ and the index-definition library in index-config/, and the
# site at /: wrybill with the site's settings and pages in wrybill/.
#
#   just up        build wrybill and sqlib's UI if needed, start the stack, load sqlib, return it to read-only
#   just dev       the same, in dev mode: requirement marks and /dev/requirements
#   just req-sync  write req/requirements.json from pm3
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

# wrybill is built at this commit: main after wrybill#10 (value sources), with the site
# (`site`, `sqlib`: home and docs pages, query pages), dev mode and doc links (`docs`) from the
# branches site/one-website, site/dev-mode and site/docs-links, and the index builder from
# index-builder (wrybill#14) stacked on them. When those merge, set this to the merge commit.
wrybill_rev := "c6b5251ef78e0ac5161e81b543775eec6cab5721"
# sqlib's runtime packages, @sparql-query-lib/runtime and runtime-oxigraph, which wrybill links
# from ../sqlib, are built from sqlib at this commit: the head of sqlib#232, whose runtime runs a
# library's exported updates, as the index builder needs. They are not on npm yet. When #232 is
# merged, set this to the merge commit; when the packages are published, wrybill depends on them
# from npm and this fetch goes.
sqlib_runtime_rev := "728425045a1a45ef8a2712b051aa540c3b50de14"
# sqlib's web UI, built from sqlib at this commit for the path /sqlib-ui/. The published
# sqlib-web image works only at the root of a host (sqlib docs/guides/deploying.md).
sqlib_ui_rev := "d04ca2550ce1bf8dd894dd820ed73d43516f8600"
# Where the sources are fetched from, each at its pinned commit: GitHub by default, or a local
# checkout (WRYBILL_DIR, SQLIB_DIR) that has the commit. wrybill is a private repository until
# it is published, so fetching it from GitHub needs access to it.
wrybill_src := env("WRYBILL_DIR", "https://github.com/recalcitrantsupplant/wrybill.git")
sqlib_src := env("SQLIB_DIR", "https://github.com/recalcitrantsupplant/sqlib.git")
build := justfile_directory() / ".build"

default:
    @just --list

# Dev mode serves /dev/requirements and the requirement marks (compose/Caddyfile). Only `just dev` sets it.
export DEMO_DEV := env("DEMO_DEV", "0")

# Build wrybill and sqlib's UI if needed, start the stack, load sqlib's libraries, then return sqlib to read-only.
[no-exit-message]
up: wrybill sqlib-ui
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

# `just up` in dev mode: the requirement marks and /dev/requirements. Refused on a public site address.
dev:
    DEMO_DEV=1 just up

# Write req/requirements.json from pm3: `pm3` is the URL of pm3's `show` tool route, and PM3_TOKEN its bearer token.
req-sync pm3=env("PM3_SHOW_URL", ""):
    python3 req/sync.py --pm3 '{{pm3}}'

# Run the query and index-config tests against the running stack, through Caddy.
test:
    just -f queries/justfile sqlib_url={{site}}/sqlib endpoint={{site}}/mining/query test
    just -f index-config/justfile sqlib={{site}}/sqlib clear-definitions demo refusals
    just _check-read-only

# Print the URLs the stack serves.
open:
    @echo "Site           {{site}}/"
    @echo "Index config   {{site}}/index-builder"
    @echo "Search         {{site}}/search?scope=lucene"
    @echo "Queries        {{site}}/queries"
    @echo "SPARQL         {{site}}/mining/query"
    @echo "Fuseki UI      {{site}}/fuseki/"
    @echo "sqlib UI       {{site}}/sqlib-ui/"
    @echo "sqlib API      {{site}}/sqlib/"
    @if [ "$DEMO_DEV" = 1 ]; then echo "Requirements   {{site}}/dev/requirements"; fi
    @echo "MCP            {{site}}/sqlib/mcp/luc  {{site}}/sqlib/mcp/luc-raw  {{site}}/sqlib/mcp/index-config"

# Stop the stack. sqlib's volume, with the loaded libraries, is kept.
down:
    {{compose}} down

# Stop the stack and delete its volumes, so the next `up` loads sqlib from nothing.
reset:
    {{compose}} down -v

# Build wrybill at wrybill_rev into compose/wrybill/ and add the site's settings, pages and search design. Skips the build when that commit is already there.
wrybill:
    #!/usr/bin/env bash
    set -euo pipefail
    out=compose/wrybill
    if [ "$(cat "$out/.rev" 2>/dev/null)" != "{{wrybill_rev}}" ] || [ ! -f "$out/index.html" ]; then
      echo "Building wrybill {{wrybill_rev}} from {{wrybill_src}}, with sqlib's runtime {{sqlib_runtime_rev}} from {{sqlib_src}}"
      rm -rf "{{build}}/wrybill" "{{build}}/sqlib" "{{build}}/dist"
      just _fetch "{{wrybill_src}}" {{wrybill_rev}} "{{build}}/wrybill"
      # wrybill's pnpm-workspace.yaml links ../sqlib/packages/runtime and runtime-oxigraph.
      just _fetch "{{sqlib_src}}" {{sqlib_runtime_rev}} "{{build}}/sqlib"
      cd "{{build}}/sqlib"
      {{run}} pnpm install --frozen-lockfile --reporter=silent --filter "@sparql-query-lib/runtime..." --filter "@sparql-query-lib/runtime-oxigraph..."
      {{run}} pnpm --filter @sparql-query-lib/runtime --filter @sparql-query-lib/runtime-oxigraph build >/dev/null
      cd "{{build}}/wrybill"
      {{run}} pnpm install --frozen-lockfile --reporter=silent
      cd packages/app
      {{run}} pnpm exec vite build --base / --outDir "{{build}}/dist" --emptyOutDir --logLevel error
      cd "{{justfile_directory()}}"
      find "$out" -mindepth 1 ! -name .gitkeep -delete
      cp -r "{{build}}/dist/." "$out/"
      echo "{{wrybill_rev}}" > "$out/.rev"
    fi
    cp wrybill/wrybill.json wrybill/mining-search.jsonld wrybill/home.html wrybill/docs.html "$out/"
    cp index-config/bundle.json "$out/index-config.bundle.json"
    # The requirements copy is served in dev mode only; Caddy also answers 404 for /dev/ without it.
    rm -rf "$out/dev"
    if [ "$DEMO_DEV" = 1 ]; then mkdir -p "$out/dev" && cp req/requirements.json "$out/dev/"; fi

# Fetch one commit of a repository (a URL or a local checkout) into an empty directory.
_fetch src rev dest:
    mkdir -p "{{dest}}"
    git -C "{{dest}}" init --quiet
    git -C "{{dest}}" fetch --quiet --depth 1 "{{src}}" {{rev}}
    git -C "{{dest}}" checkout --quiet FETCH_HEAD

# Build sqlib's web UI at sqlib_ui_rev for /sqlib-ui/ into compose/sqlib-ui/. Skips the build when that commit is already there.
sqlib-ui:
    #!/usr/bin/env bash
    set -euo pipefail
    out=compose/sqlib-ui
    if [ "$(cat "$out/.rev" 2>/dev/null)" != "{{sqlib_ui_rev}}" ] || [ ! -f "$out/index.html" ]; then
      echo "Building sqlib's web UI {{sqlib_ui_rev}} from {{sqlib_src}}"
      rm -rf "{{build}}/sqlib-src"
      just _fetch "{{sqlib_src}}" {{sqlib_ui_rev}} "{{build}}/sqlib-src"
      tag="{{project}}-sqlib-ui:{{sqlib_ui_rev}}"
      {{run}} docker build --quiet -f "{{build}}/sqlib-src/Dockerfile.web" --build-arg NUXT_APP_BASE_URL=/sqlib-ui/ \
        --build-arg SOURCE_COMMIT={{sqlib_ui_rev}} -t "$tag" "{{build}}/sqlib-src" >/dev/null
      find "$out" -mindepth 1 ! -name .gitkeep -delete
      id=$(docker create "$tag")
      docker cp "$id":/site/. "$out/"
      docker rm "$id" >/dev/null
      echo "{{sqlib_ui_rev}}" > "$out/.rev"
    fi
    # Caddy answers /sqlib-ui/config.json with this site's origin (compose/Caddyfile).
    rm -f "$out/config.json"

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
