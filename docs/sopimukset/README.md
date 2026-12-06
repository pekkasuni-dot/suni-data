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

Tulossa (päätös 126 kohta 4): `suni.clouds/1` ja `suni.wind/1` Auroran nykyisestä pilvi- ja tuulimuodosta (`data.suniapps.com`).
