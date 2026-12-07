# suni.clouds/1 – Auroran pilviennusteet

Kirjattu 7.12.2026 (päätös 126, kohta 4) **sellaisenaan** siitä muodosta, jota revontulivahti julkaisee. Data ja polut eivät
muuttuneet tässä yhteydessä. Ketju (`pilvidata-*.yml`, `ecmwf-7d.yml` ja niiden skriptit) siirretään tänne vasta, kun Aurora
lukee R2:ta ensin ja versiot 1.0 ja 1.0.1 ovat poistuneet käytöstä; säilö ja polut eivät silloinkaan muutu.

- **Tiedostot:** säilö `aurora-data`, julkinen osoite `https://data.suniapps.com/data/<tiedosto>`. Samat tiedostot myös
  revontulivahdin GitHub Pagesissa (`…/revontulivahti/data/`), jota versiot 1.0 ja 1.0.1 lukevat ensin. **Muut sovellukset
  lukevat `data.suniapps.com`ia**, eivät Pagesia.
- **Tuottaja:** revontulivahti `scripts/fetch-clouds.py` (ECMWF), `fetch-clouds-icon_eu.py`, `fetch-clouds-harmonie.py`,
  `fetch-clouds-edited.py` (IL editoitu), `fetch-ecmwf-7d.py`; PNG-koodaus `scripts/cloud_png.py`, harvennus `grid_resample.py`.
- **Lukijat:** Aurora (`index.html`, `aurora-core.js`), hälytysajo (`alerts/cloud-models.js`), Eräkartat (`src/forecast/`).
- **Skeema:** [pilvet.schema.json](pilvet.schema.json): juuritaso = metatiedosto, muut tiedostolajit `$defs`-osioina.
  Tarkistus `tools/tarkista_aurora.py` (skeema + hila, ajat, PNG:n koko, tavumäärät, ajon tunniste).
- **Lisenssit:** ECMWF Open Data CC BY 4.0; ICON-EU © Deutscher Wetterdienst (GeoNutzV); HARMONIE ja IL editoitu
  © Ilmatieteen laitos, CC BY 4.0.

## Tiedostot
| Tiedosto | Laji (`$defs`) | Milloin |
|---|---|---|
| `clouds-<malli>-meta.json` | `meta` (juuri) | aina; lue ensin |
| `clouds-<malli>-stepNN.json` | `askel` | `NN` = 00 … `stepCount`−1 |
| `clouds-<malli>-layers-stepNN.json` | `kerrokset` | kun `layerFiles` |
| `clouds-<malli>-fog-stepNN.json` | `sumu` | kun `fogFiles` (puuttuu = false) |
| `clouds-ecmwf.json` | `koko` | ECMWF koko ennuste yhdessä tiedostossa (vara, hälytysajo) |
| `e7d-<rivi>-<sarake>.json` | `ruutu7vrk` | ECMWF 7 vrk, 2,5° ruudut (rivi 0 = 55 °N, sarake 0 = 30 °W) |

Mallit 7.12.2026: `ecmwf` (55–85 °N, 30 °W–60 °E, 0,25°, 17 askelta 3 h), `icon_eu` (55–70,5 °N, 23,5 °W–62,5 °E,
0,0625°, 31 askelta 1 h), `harmonie` (55–73,5 °N, 1 °W–35 °E, ~0,045°, 31 askelta 1 h), `edited` (58–72,6 °N, 4–36 °E,
~0,067°, ~32 askelta 1 h). Alue ja tarkkuus luetaan aina metasta, ei tästä taulukosta.

## Meta
| Kenttä | Pakollinen | Merkitys |
|---|---|---|
| `lat0`, `lat1`, `lon0`, `lon1` | kyllä | Ensimmäisen ja viimeisen hilapisteen koordinaatit (pisteet, ei ruutujen kulmat). |
| `nlat`, `nlon`, `dlat`, `dlon` | kyllä | Pisteiden määrä ja väli; `lat1 = lat0 + (nlat−1)·dlat` (sama lon). Laske väli rajoista, älä luota pyöristettyyn `dlat`:iin. |
| `times` | kyllä | Askelten voimassaoloajat, ms UTC, kasvava; pituus = `stepCount`. |
| `stepCount` | kyllä | Askeltiedostojen määrä. |
| `model` | kyllä | Mallin tunnus (`[a-z0-9_]+`). |
| `generated` | kyllä | Julkaisuaika, ms UTC. |
| `hasLayers`, `layerFiles` | kyllä | Onko kerrostiedostot. |
| `fogFiles`, `windFiles` | – | Sumutiedostot; editoidun mallin pintatuuli (`wind-edited-surface-*`). Puuttuu = false. |
| `run` | – | Mallin ajo: ms (ecmwf, edited) tai ISO 8601 UTC (harmonie, icon_eu). |
| `missing` | – | 255: PNG-arvo 255 = ei dataa (editoitu, vino malli-alue). |
| `source`, `producer` | – | Lähde (ecmwf/aws) ja FMI:n tuottaja; vain tiedoksi. |
| `schema` | kyllä | `suni.clouds/1` (myös `clouds-ecmwf.json` ja `e7d-*`; ei askeltiedostoissa). Tuottajat kirjoittavat sen 7.12.2026 alkaen (`scripts/data_schema.py`). |

## Askeleet
- `t0` (ms) = **ajon tunniste**, ei askeleen aika: `meta.times[0]` tai, kun `t0Kind` = `"run"`, `meta.run` millisekunteina
  (editoidulla aina `run`). Askel, jonka `t0` ei vastaa metaa, on toisesta ajosta: lukija hylkää sen ja lukee metan uudelleen.
- Kentät (`vals`, `valsLow`/`valsMid`/`valsHigh`, `vis`) ovat base64-koodattuja 8 bitin harmaasävy-PNG:itä, leveys `nlon`,
  korkeus `nlat`, **rivi 0 = `lat0` (etelä)**, sarake 0 = `lon0`. Pilvet: arvo = pilvisyys % 0–100 (255 = ei dataa, jos
  `missing`). Sumu: arvo = näkyvyys / 50 m, 0–100 (100 = 5 km tai enemmän). Pura PNG itse (ei canvasin kautta: selain voi
  lisätä kohinaa) ja rajaa arvot.
- `clouds-ecmwf.json`: hila + `times` + `vals` kokonaislukutaulukkona `[aika][rivi S→N][sarake W→E]`.
- `e7d-*`: `n`×`n` pistettä välein `d` alkaen (`lat0`, `lon0`), tavut base64:nä `[aika][rivi S→N][sarake W→E]`:
  `tcc` = pilvisyys % 0–100, `t2m` = (°C + `t2mOff`) · `t2mScale`, `ws` = tuulen nopeus m/s · `wsScale`.

## Versiointi
Kuten [README](../README.md): kentän lisääminen ei riko; kentän poisto tai merkityksen muutos (esim. PNG:n arvoasteikko,
rivien järjestys) julkaistaan uuteen polkuun (`/v2/`) rinnalle.
