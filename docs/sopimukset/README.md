# Datasopimukset

Päätös 126 (6.12.2026). Jokaisella suni-datan julkaisemalla datatuotteella on täällä sopimus: kuvaus (`.md`) ja
JSON Schema (`.schema.json`, draft 2020-12). Julkaiseva työnkulku ajaa `tools/tarkista.py`:n ennen vientiä R2:een,
eikä sopimusta rikkovaa dataa julkaista. `tests/test_sopimukset.py` tarkistaa, että pipelinen tuottama data
vastaa sopimusta, ja että tiedoston `schema`-kenttä on sama koodissa ja sopimuksessa.

## Versiointi
- Jokaisen tuotteen juuritasolla on kenttä `schema`, muotoa `suni.<tuote>/<versio>` (esim. `suni.erakartat.kohteet/1`).
- **Ei riko:** uuden kentän lisääminen, uusi arvo vapaatekstikenttään. Sovellusten pitää ohittaa tuntemattomat kentät.
- **Rikkoo:** kentän poisto, nimen tai tyypin muutos, uusi arvo luettelokenttään (esim. `laji`), geometrian tyypin muutos.
  Rikkova muutos julkaistaan uuteen polkuun (`/v2/`) ja uudella `schema`-versiolla; vanha polku julkaistaan rinnalla niin
  kauan kuin jokin kaupasta asennettu sovellusversio lukee sitä.

## Tuotteet
| Sopimus | Tiedosto R2:ssa | Kuvaus |
|---|---|---|
| `suni.erakartat.kohteet/1` | `erakartat-data` / `v1/kohteet.geojson` | [erakartat/kohteet.md](erakartat/kohteet.md) |
| `suni.erakartat.reitit/1` | `erakartat-data` / `v1/routes.geojson` | [erakartat/reitit.md](erakartat/reitit.md) |
| `suni.erakartat.paketit/1` | `erakartat-data` / `v1/packages/manifest.json` (+ paketit ja korkeusdata) | [erakartat/paketit.md](erakartat/paketit.md) |
| `suni.autokartta.kohteet/1` | `autokartta-data` / `v1/kohteet.geojson` | [autokartta/kohteet.md](autokartta/kohteet.md) |
| `suni.clouds/1` | `aurora-data` / `data/clouds-*`, `data/e7d-*` | [aurora/pilvet.md](aurora/pilvet.md) |
| `suni.wind/1` | `aurora-data` / `data/wind-*` | [aurora/tuuli.md](aurora/tuuli.md) |

Auroran sopimukset (päätös 126 kohta 4) on kirjattu revontulivahdin nykyisestä muodosta sellaisenaan. Data tehdään vielä
revontulivahdissa, joten julkaisua ei tarkisteta täällä ennen vientiä; sen sijaan `aurora-sopimus.yml` tarkistaa julkaistun
datan (`https://data.suniapps.com/data/`) viikoittain `tools/tarkista_aurora.py`:llä, ja `tests/test_aurora.py` tarkistaa
oikeat metatiedostot (7.12.2026) ja tuottajien koodauksella tehdyt askeleet. Kentässä `schema` on vielä tyhjää; se on
skeemassa valinnainen, kunnes tuottajat lisäävät sen (kentän lisääminen ei riko).
