# suni.erakartat.paketit/1 – offline-pakettien manifesti

- **Tiedosto:** `v1/packages/manifest.json` säilössä `erakartat-data` (`Cache-Control: no-cache`). Paketit samassa kansiossa:
  `v1/packages/<id>-<pvm>.pmtiles` (vektorikartta, Protomaps, z0–14) ja `v1/packages/<id>-dem-<pvm>.pmtiles` (korkeusdata,
  Terrarium WebP, z0–12). Tiedostonimi vaihtuu jokaisessa ajossa, joten vanhat tiedostot pysyvät ladattavina.
- **Tuottaja:** `erakartat/packages.py`, työnkulut `erakartat-paketit.yml` (manifesti + kartat) ja sen jälkeen `erakartat-dem.yml`
  (lisää `dem`-kentät). Molemmat vain käsin.
- **Lukija:** Eräkartat (`src/packages.js`: luettelo, lataus, sha256-tarkistus, päivitysten tunnistus; puistojen rajat).
- **Skeema:** [paketit.schema.json](paketit.schema.json). Koko ajossa vähintään 40 pakettia (6.11.2026: 73).
- **Lisenssit:** kartta © OpenStreetMap contributors (ODbL) / Protomaps; korkeusdata Mapterhorn (Suomessa Maanmittauslaitos 2 m, CC BY 4.0);
  rajaukset SYKE / Metsähallitus (CC BY 4.0).

## Rakenne
| Kenttä | Pakollinen | Merkitys |
|---|---|---|
| `schema` | kyllä | `suni.erakartat.paketit/1` |
| `version` | kyllä | Protomaps-buildin päivä `YYYYMMDD`. |
| `maxzoom` | kyllä | Karttapakettien suurin zoom (14). |
| `packages[]` | kyllä | Ks. alla. |

Paketti: `id` (slug, pysyvä), `name`, `bbox` [w, s, e, n], `geometry` (MultiPolygon tai null, ~90 m:iin yksinkertaistettu
rajaus), `label` [lon, lat] tai null, `bytes`, `sha256` (64 heksaa), `url` (https, absoluuttinen, `.pmtiles`) ja
valinnainen `dem` {`bytes`, `sha256`, `url`}. Sovellus tunnistaa päivityksen `sha256`:n muutoksesta.
