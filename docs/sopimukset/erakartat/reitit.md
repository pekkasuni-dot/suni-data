# suni.erakartat.reitit/1 – vaellusreitit

- **Tiedosto:** `v1/routes.geojson` säilössä `erakartat-data`.
- **Tuottaja:** `erakartat/routes.py` + `linkcheck.py`, työnkulku `erakartat-reitit.yml` (ma klo 03.41 UTC ja käsin).
- **Lukija:** Eräkartat (`src/routes.js`, reittiprofiili).
- **Skeema:** [reitit.schema.json](reitit.schema.json). Vähimmäismäärä julkaisussa 400 reittiä (6.11.2026: 629).
- **Lisenssi:** © OpenStreetMap contributors (ODbL), kenttä `attribution`.

## Rakenne
GeoJSON `FeatureCollection` (`schema`, `attribution`, `features`). Jokainen reitti on yksi `MultiLineString` (OSM-relaation
tiet, ~2 m:n yksinkertaistus, päätös 48), `id` juokseva kokonaisluku. Vain vähintään 1,5 km:n reitit.

| Kenttä | Pakollinen | Tyyppi | Merkitys |
|---|---|---|---|
| `nimi` | kyllä | merkkijono | `name:fi` tai `name`, muuten "Reitti <tunnus>". |
| `pituus` | kyllä | luku (km, 1 des.) | OSM:n `distance`, jos järkevä, muuten geometriasta. |
| `osm` | kyllä | `relation/<id>` | Pysyvä tunniste (sovellus käyttää ladatun reitin avaimena). |
| `tunnus` | – | merkkijono | `ref`. |
| `verkko` | – | `iwn`/`nwn`/`rwn`/`lwn` | Reittiverkon taso. |
| `merkinta` | – | merkkijono | `osmc:symbol`. |
| `www` | – | URL | Tarkistettu toimivaksi. |
| `kuvaus` | – | merkkijono ≤ 300 | `description`. |
