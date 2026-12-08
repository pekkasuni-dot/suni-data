# suni.autokartta.kohteet/1 – nopeuskamerat, levähdysalueet ja huoltoasemat

- **Tiedosto:** `v1/kohteet.geojson` säilössä `autokartta-data`, julkinen osoite `https://autokartta-data.suniapps.com/v1/kohteet.geojson`.
- **Tuottaja:** `autokartta/autokartta_kohteet.py`, työnkulku `autokartta-kohteet.yml` (ma klo 04.17 UTC ja käsin).
- **Lukija:** Autoilijan kartta (repo `autoilijan-kartta`, `src/places.js`): hakee kerran viikossa, varalla sovelluksen mukana tuleva kopio.
- **Skeema:** [kohteet.schema.json](kohteet.schema.json). Vähimmäismäärä julkaisussa 800 kohdetta (12/2026: n. 1 050 kameraa + levähdysalueet).
- **Lisenssi:** © OpenStreetMap contributors (ODbL), kenttä `attribution`.

## Rakenne
GeoJSON `FeatureCollection` (`schema`, `attribution`, `generated`, `features`). Jokainen kohde on `Point`, `id` juokseva
kokonaisluku (ei pysyvä; pysyvä tunniste on `osm`).

| Kenttä | Pakollinen | Tyyppi | Merkitys |
|---|---|---|---|
| `laji` | kyllä | `nopeuskamera` / `levahdysalue` / `huoltoalue` / `huoltoasema` | `highway=speed_camera` tai `enforcement=maxspeed`; `highway=rest_area`; `highway=services`; `amenity=fuel`. |
| `osm` | kyllä | `node/<id>`, `way/<id>`, `relation/<id>` | OSM-kohde. Kameralle relaatio, jos kamera on `enforcement`-relaation jäsen. |
| `suunta` | – | kokonaisluku 0–359 | Kameran OSM-`direction` asteina, jos annettu (merkitys vaihtelee kartoittajittain). |
| `ajosuunta` | – | kokonaisluku 0–359 | Valvottu kulkusuunta `enforcement`-relaation jäsenistä `from` -> `to` (tai `device`). |
| `rajoitus` | – | kokonaisluku km/h | Kameran tai relaation `maxspeed`, muuten lähimmän alle 35 m päässä olevan tien `maxspeed` (`FI:urban` 50, `FI:rural` 80). |
| `ketju` | – | merkkijono ≤ 40 | Huoltoaseman `brand`. |
| `aukiolo` | – | merkkijono ≤ 120 | Huoltoaseman `opening_hours` (OSM-muoto). |
| `nimi` | – | merkkijono ≤ 80 | `name:fi` tai `name`. |
| `palvelut` | – | lista: `wc`, `polttoaine`, `ruoka`, `kahvila` | Alueen omat tagit ja OSM-kohteet 250 m:n säteellä. |

Saman paikan kamerat (5 desimaalia), alle 120 m:n päässä toisistaan olevat alueet ja alle 50 m:n päässä toisistaan olevat huoltoasemat yhdistetään. Polttoaineen hintoja ei ole (ei avointa lähdettä).
