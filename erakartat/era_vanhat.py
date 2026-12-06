"""Jo kerätyt Eräluvat-varauslinkit nykyisestä kohdekannasta (käyttäjän päätös 5.11.2026: ei uutta Eräluvat-keruuta,
varauslinkit säilytetään sellaisinaan eivätkä päivity). Korvaa kohteet.yml:ssä pipeline/eraluvat.py:n.

Käyttö: python pipeline/era_vanhat.py kohteet.geojson era.json
Lukee kohteet, joilla on `era`-linkki, ja kirjoittaa ne samassa muodossa kuin eraluvat.py ([{nimi, lat, lon, url}]),
jolloin kohteet.py liittää ne samoihin tupiin kuin ennenkin. Jos linkkejä ei löydy (tiedosto puuttuu, rikki tai ilman
linkkejä), lopetetaan virheellä: muuten seuraava ajo kirjoittaisi kannan ilman varauslinkkejä ja ne katoaisivat pysyvästi.
Vain standardikirjasto.
"""

import json
import sys
from pathlib import Path


def extract(fc: dict) -> list[dict]:
    out = []
    seen = set()
    for f in fc.get("features", []):
        p = f.get("properties") or {}
        url = p.get("era")
        if not url or url in seen:
            continue
        try:
            lon, lat = f["geometry"]["coordinates"][:2]
        except (KeyError, TypeError, ValueError):
            continue
        seen.add(url)
        out.append({"nimi": p.get("nimi") or "", "lat": lat, "lon": lon, "url": url})
    return out


def main(src: Path, dst: Path) -> int:
    try:
        fc = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"::error::Nykyistä kohdekantaa ei voi lukea ({e}); ei jatketa, jotta varauslinkit eivät katoa", file=sys.stderr)
        return 1
    era = extract(fc)
    if not era:
        print("::error::Nykyisessä kohdekannassa ei ole varauslinkkejä; ei jatketa, jotta ne eivät katoa", file=sys.stderr)
        return 1
    dst.write_text(json.dumps(era, ensure_ascii=False), encoding="utf-8")
    print(f"Varauslinkkejä nykyisestä kannasta: {len(era)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
