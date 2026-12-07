# suni.wind/1 – Auroran tuuliennusteet

Kirjattu 7.12.2026 (päätös 126, kohta 4) **sellaisenaan** siitä muodosta, jota revontulivahti julkaisee; data ja polut
ennallaan. Siirto tänne samoin ehdoin kuin [pilvet](pilvet.md).

- **Tiedostot:** säilö `aurora-data`, `https://data.suniapps.com/data/<tiedosto>` (myös revontulivahdin GitHub Pages
  versioille 1.0 ja 1.0.1). Muut sovellukset lukevat `data.suniapps.com`ia.
- **Tuottaja:** revontulivahti `scripts/fetch-wind-ecmwf.py`, `fetch-wind-icon_eu.py`, `fetch-wind-harmonie.py` ja
  `fetch-clouds-edited.py` (editoidun mallin pintatuuli). Tuuli on aina samalta alueelta kuin saman mallin pilvet
  (`model_areas.py`), mutta hila voi olla harvempi (ICON-EU 0,125°, HARMONIE ~0,09°).
- **Lukijat:** Aurora (`index.html`: hiukkasanimaatio, lippu), Eräkartat (`src/forecast/`).
- **Skeema:** [tuuli.schema.json](tuuli.schema.json); tarkistus `tools/tarkista_aurora.py`.
- **Lisenssit:** kuten pilvillä (ECMWF CC BY 4.0, DWD GeoNutzV, Ilmatieteen laitos CC BY 4.0).

## Tiedostot
| Tiedosto | Laji (`$defs`) | Huom. |
|---|---|---|
| `wind-<malli>-<taso>-meta.json` | `meta` (juuri) | mallit `ecmwf`, `icon_eu`, `harmonie` × tasot `surface`, `850`, `500`, `300`; `edited` vain `surface` |
| `wind-<malli>-<taso>-stepNN.json` | `askel` | `NN` = 00 … `stepCount`−1 |
| `wind-ecmwf-<taso>.json` | `koko` | ECMWF koko ennuste yhdessä tiedostossa (vara) |

## Meta
Hila (`lat0`, `lat1`, `lon0`, `lon1`, `nlat`, `nlon`, `dlat`, `dlon`), `times`, `generated` ja `run` kuten
[pilvillä](pilvet.md#meta). Lisäksi:

| Kenttä | Pakollinen | Merkitys |
|---|---|---|
| `model` | kyllä | Mallin tunnus. |
| `level` | kyllä | `surface` (10 m) tai painepinta hPa: `850` (~1,5 km), `500` (~5,5 km), `300` (~9 km). |
| `vmin`, `vmax` | kyllä | Kvantisointialue m/s (7.12.2026 −80…80). |
| `stepCount` | kyllä (meta) | Askeltiedostojen määrä = `times`:n pituus. |
| `levelLabel`, `altitudeText` | – | Suomenkielinen nimi ja korkeus, vain tiedoksi (lukija kääntää itse). |
| `schema` | kyllä | `suni.wind/1` (myös `wind-ecmwf-<taso>.json`; ei askeltiedostoissa). 7.12.2026 alkaen. |

## Askel
`t0` = ajon tunniste (`meta.times[0]` tai `meta.run` ms). `u` (itään) ja `v` (pohjoiseen) ovat base64-koodattuja tavuja,
`nlat`·`nlon` kumpikin, järjestys `[rivi S→N][sarake W→E]` (rivi 0 = `lat0`); arvo m/s = tavu / 255 · (`vmax` − `vmin`) +
`vmin`. Suunta, johon tuuli puhaltaa = `atan2(u, v)`. Kokotiedostossa `u` ja `v` ovat `[aika][rivi][sarake]`.
Editoidun mallin puuttuvat ruudut (vino alue) ovat 0 m/s (tavu 128); alue rajataan pilvimetan `missing`-ruuduilla.
