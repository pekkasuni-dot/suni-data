# suni-data

Suni-sovellusten yhteinen, julkinen datarepo (päätös 126, 6.12.2026). Täällä ajetaan datan keruu ja käsittely
(GitHub Actions, julkisessa repossa ilmaiset minuutit), ja valmis data julkaistaan Cloudflare R2:een. Jokaisella
datatuotteella on oma säilö, oma kirjoitusavain, oma aliverkkotunnus ja **sopimus** ([docs/sopimukset/](docs/sopimukset/)),
jota vasten tulosteet tarkistetaan ennen julkaisua.

## Tuotteet
| Tuote | Säilö | Julkinen osoite | Työnkulut |
|---|---|---|---|
| Eräkartat: kohteet, reitit, offline-paketit, korkeusdata | `erakartat-data` | `https://erakartat-data.suniapps.com/v1/` (liitetään) | `erakartat-*.yml` |

| Autoilijan kartta: nopeuskamerat, levähdysalueet ja huoltoasemat (sopimus `suni.autokartta.kohteet/1`) | `autokartta-data` | `https://autokartta-data.suniapps.com/v1/` (liitetään) | `autokartta-kohteet.yml` |
| Aurora: pilvi- ja tuuliennusteet (sopimukset `suni.clouds/1`, `suni.wind/1`) | `aurora-data` | `https://data.suniapps.com/data/` | tehdään vielä revontulivahdissa; täällä vain `aurora-sopimus.yml` (tarkistus) |

Auroran pilvi- ja tuuliennusteiden ketju siirretään tänne päätöksen 126 vaiheessa 2, kun Aurora lukee R2:ta ensin ja
versiot 1.0 ja 1.0.1 ovat poistuneet käytöstä.

## Rakenne
- `autokartta/` – Autoilijan kartan kiinteä data (Python 3, standardikirjasto) testeineen (7.12.2026).
- `erakartat/` – Eräkarttojen pipeline (Python 3, standardikirjasto) testeineen. Siirretty Karttasovellus-reposta 6.12.2026.
- `docs/sopimukset/` – datasopimukset (kuvaus + JSON Schema).
- `tools/tarkista.py` – sopimustarkistus (`jsonschema`), ajetaan jokaisessa julkaisussa.
- `tools/tarkista_aurora.py` – Auroran pilvi- ja tuulidatan tarkistus (skeema + hila, PNG:n koko, tavumäärät).
- `tests/` – sopimustestit. `.github/actions/r2/` – rclone ja R2-asetukset salaisuuksista.

## Testit
```
pip install -r requirements.txt
(cd erakartat && python3 -m unittest test_kohteet test_era_vanhat test_linkcheck test_routes test_packages)
(cd autokartta && python3 -m unittest test_autokartta_kohteet)
python3 -m unittest discover -s tests
```

## Asetukset (Settings > Secrets and variables > Actions)
| Nimi | Laji | Arvo |
|---|---|---|
| `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | salaisuus | `erakartat-data`-säilöön rajattu Object Read & Write -avain |
| `R2_ACCOUNT_ID` | salaisuus | Cloudflaren tilitunnus |
| `ERAKARTAT_SIEMEN_URL` | muuttuja | Vain ensimmäistä kohdeajoa varten: Karttasovelluksen vanha `.../proto/kohteet.geojson` (varauslinkit) |
| `ERAKARTAT_DATA_URL` | muuttuja (valinnainen) | Julkinen osoite manifestin paketti-URLeihin, oletus `https://erakartat-data.suniapps.com` |
| `AUTOKARTTA_R2_ACCESS_KEY_ID`, `AUTOKARTTA_R2_SECRET_ACCESS_KEY` | salaisuus | `autokartta-data`-säilöön rajattu Object Read & Write -avain |
| `ERAKARTAT_R2_BUCKET` | muuttuja (valinnainen) | Säilön nimi, oletus `erakartat-data` |

## Turvasäännöt (päätös 126)
- R2:een julkaistaan vain `main`-haaralta (haaralla ajo tekee kaiken muun, myös sopimustarkistuksen).
- Avaimet vain repon salaisuuksissa, yksi avain säilöä kohti. Ei avaimia koodiin, lokeihin eikä keskusteluihin.
- Fork-PR:t eivät saa salaisuuksia: Settings > Actions > "Require approval for all outside collaborators".
- Uusi työnkulku arvioidaan minuuteissa ja levytilassa ennen lisäämistä (tavallinen ajokone 6 h / ~14 Gt).

## Lisenssi
Koodin lisenssi päättämättä (ilman LICENSE-tiedostoa kaikki oikeudet pidätetään). Datan lisenssit kunkin sopimuksen
kohdalla (mm. OSM ODbL, Lipas CC BY 4.0, MML CC BY 4.0).
