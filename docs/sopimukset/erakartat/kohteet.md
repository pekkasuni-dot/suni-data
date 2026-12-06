# suni.erakartat.kohteet/1 – retkikohteet

- **Tiedosto:** `v1/kohteet.geojson` säilössä `erakartat-data` (julkinen osoite `https://erakartat-data.suniapps.com/v1/kohteet.geojson`, kun aliverkkotunnus on liitetty). Rinnalla tilastot `v1/kohteet-stats.json` (ei sopimusta, vain seurantaan).
- **Tuottaja:** `erakartat/kohteet.py` + `linkcheck.py`, työnkulku `erakartat-kohteet.yml` (ma klo 03.17 UTC ja käsin).
- **Lukija:** Eräkartat (`src/kohteet.js`).
- **Skeema:** [kohteet.schema.json](kohteet.schema.json). Vähimmäismäärä julkaisussa 8 000 kohdetta (6.11.2026: 11 290).
- **Välimuisti:** `Cache-Control: public, max-age=3600`.
- **Lisenssi:** yhdistetty kanta ODbL (© OpenStreetMap contributors); sisältää Lipaksen (Jyväskylän yliopisto, CC BY 4.0) dataa ja Eräluvat.fi-linkkejä (Metsähallitus). Maininta kentässä `attribution`.

## Rakenne
GeoJSON `FeatureCollection`, juuressa `schema`, `attribution`, `features`. Jokainen kohde on `Point` (WGS84, lon 15–40, lat 55–72), `id` juokseva kokonaisluku (ei pysyvä tunniste ajosta toiseen).

| Kenttä | Pakollinen | Tyyppi | Merkitys |
|---|---|---|---|
| `laji` | kyllä | luettelo | `autiotupa`, `varaustupa`, `paivatupa`, `kota`, `laavu`, `katos`, `tulipaikka`, `lintutorni`, `nakotorni`. Uusi laji = rikkova muutos. |
| `nimi` | kyllä | merkkijono | Voi olla tyhjä. |
| `src` | kyllä | merkkijono | Lähteet: `osm`, `lipas`, `era` yhdistettynä `+`:lla (esim. `osm+lipas+era`). |
| `osm` | – | `n123` / `w123` / `r123` / `a123` | OSM-tunniste (osmium type_id; `a` = alueeksi muunnettu tie tai relaatio). |
| `lipas` | – | luku | Lipas-tunniste. |
| `era` | – | URL | Eräluvat.fi-varaussivu (ei päivity 5.11.2026 jälkeen). |
| `www` | – | URL | Tarkistettu toimivaksi julkaisuhetkellä (kuolleet poistettu). |
| `lisatieto` | – | merkkijono ≤ 300 | Lipaksen kommentti. |
| `tulisija`, `paikkoja`, `maksu`, `varaus`, `yllapitaja`, `wc`, `vesi`, `paasy` | – | merkkijono | OSM-tagien arvot sellaisinaan (fireplace, capacity, fee, reservation, operator, toilets, drinking_water, access). |
