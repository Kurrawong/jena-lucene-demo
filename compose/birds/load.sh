#!/bin/sh
# Loads the birds dataset into TDB2 and builds its two Lucene indexes, inside the
# fork's image. compose.yaml runs it once, as the fuseki-load service, before Fuseki
# starts. The release is mounted at /birds (`just birds` unpacks it into
# compose/birds/release/); the databases live in the birds-db volume.
#
# Each file goes into its own named graph, as the birds dataset's README says: its
# config.ttl sets tdb2:unionDefaultGraph true, so a query sees the union of the
# named graphs and nothing loaded into the default graph.
#
# A volume already loaded from the same release is left alone, so a restart is quick.
set -eu

db=/fuseki/databases
tag=$(cat /birds/.tag)
jar=/fuseki/jena-fuseki-server.jar

if [ "$(cat "$db/.birds-tag" 2>/dev/null || true)" = "$tag" ]; then
  echo "birds $tag is already loaded"
  exit 0
fi

echo "Loading birds $tag"
rm -rf "$db"/* "$db/.birds-tag"
cd /birds
for f in ontology/*.ttl vocab/*.ttl data/*.ttl catalogue.ttl rules/expected/*.nt; do
  java -cp "$jar" tdb2.tdbloader --loc "$db/birds" --graph "https://example.org/birds/graph/${f%.*}" "$f" >/dev/null 2>&1
  echo "  $f"
done
java -cp "$jar" org.apache.jena.query.text.cmd.shacltextindexer --desc=/birds/fuseki/config.ttl 2>&1 \
  | grep -E "Index '.*' complete|WARN|ERROR" || true
echo "$tag" > "$db/.birds-tag"
