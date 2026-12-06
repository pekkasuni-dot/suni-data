#!/usr/bin/env bash
# Lataa Suomen OSM-otteen (finland-latest.osm.pbf). Geofabrik ensin, uusinnat myös yhteysvirheistä
# (curl --retry ei oletuksena uusi "Failed to connect" -virhettä), sitten peilipalvelin openstreetmap.fr.
# Käyttö: tools/lataa-osm.sh kohde.osm.pbf
set -uo pipefail
out="${1:?kohdetiedosto puuttuu}"
urls=(
  "https://download.geofabrik.de/europe/finland-latest.osm.pbf"
  "https://download.openstreetmap.fr/extracts/europe/finland-latest.osm.pbf"
)
for u in "${urls[@]}"; do
  if curl -sSfL --retry 4 --retry-all-errors --retry-delay 20 --connect-timeout 30 -o "$out" "$u"; then
    size=$(stat -c %s "$out")
    if [ "$size" -gt 100000000 ]; then
      echo "::notice::OSM-ote $u ($((size / 1048576)) Mt)"
      exit 0
    fi
    echo "::warning::$u: liian pieni tiedosto ($size tavua)"
  else
    echo "::warning::$u ei vastannut, kokeillaan seuraavaa"
  fi
done
echo "::error::Suomen OSM-otetta ei saatu mistään lähteestä"
exit 1
