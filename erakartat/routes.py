"""Vaellusreitit: OSM route=hiking -relaatiot -> routes.geojson.

Käyttö: python pipeline/routes.py hiking.osm.pbf out/routes.geojson

Syöte on `osmium tags-filter ... r/route=hiking` -tuloste (relaatiot + niiden jäsenet).
Jokaisesta reittirelaatiosta tehdään yksi MultiLineString-kohde, jossa on nimi, tunnus, verkko,
pituus (km) ja merkintä. Geometria yksinkertaistetaan ~2 m:n tarkkuuteen (päätös 48: 20 m:n
yksinkertaistus oikaisi mutkat suoriksi pätkiksi, jotka eivät seuranneet pohjakartan polkuja).
Lisenssi: © OpenStreetMap contributors (ODbL).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from packages import _dp  # noqa: E402  (Douglas-Peucker)

EPS = 0.00002  # asteina, ~2 m (pohjois-etelä; itä-länsi ~1 m 62° leveydellä)
MIN_KM = 1.5
# Datasopimus (päätös 126): docs/sopimukset/erakartat/reitit.md
SCHEMA = "suni.erakartat.reitit/1"
NETWORKS = {"iwn": "kansainvälinen", "nwn": "valtakunnallinen", "rwn": "alueellinen", "lwn": "paikallinen"}


def _hav_km(a, b) -> float:
    r = 6371.0088
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    dp, dl = p2 - p1, math.radians(b[0] - a[0])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def line_km(line) -> float:
    return sum(_hav_km(line[i], line[i + 1]) for i in range(len(line) - 1))


def _num(s):
    try:
        return float(str(s).lower().replace("km", "").replace(",", ".").strip())
    except ValueError:
        return None


def build(relations, ways):
    """relations: [{id, tags, ways:[way-id]}]; ways: {id: [[lon, lat], ...]} -> FeatureCollection."""
    feats = []
    for rel in relations:
        t = rel["tags"]
        if t.get("route") != "hiking":
            continue
        name = (t.get("name:fi") or t.get("name") or "").strip()
        ref = (t.get("ref") or "").strip()
        if not (name or ref):
            continue
        if t.get("access") in ("no", "private") or t.get("disused") or t.get("abandoned"):
            continue
        lines, seen, km = [], set(), 0.0
        for w in rel["ways"]:
            if w in seen or w not in ways or len(ways[w]) < 2:
                continue
            seen.add(w)
            km += line_km(ways[w])
            s = _dp([[round(x, 5), round(y, 5)] for x, y in ways[w]], EPS)
            if len(s) >= 2:
                lines.append(s)
        if not lines:
            continue
        net = t.get("network", "")
        tagged = _num(t.get("distance"))
        length = tagged if tagged and 0.5 * km <= tagged <= 2 * km else km
        if length < MIN_KM:
            continue
        p = {"nimi": name or f"Reitti {ref}", "pituus": round(length, 1), "osm": f"relation/{rel['id']}"}
        if ref:
            p["tunnus"] = ref
        if net in NETWORKS:
            p["verkko"] = net
        if t.get("osmc:symbol"):
            p["merkinta"] = t["osmc:symbol"]
        www = t.get("website") or t.get("url")
        if www:
            p["www"] = www
        if t.get("description"):
            p["kuvaus"] = t["description"][:300]
        feats.append({"type": "Feature", "id": len(feats) + 1, "geometry": {"type": "MultiLineString", "coordinates": lines}, "properties": p})
    return {
        "type": "FeatureCollection",
        "schema": SCHEMA,
        "attribution": "© OpenStreetMap contributors (ODbL)",
        "features": feats,
    }


def read_pbf(path):
    import osmium

    relations, ways = [], {}
    for o in osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY | osmium.osm.RELATION).with_locations():
        if o.is_way():
            try:
                ways[o.id] = [[n.lon, n.lat] for n in o.nodes]
            except Exception:  # noqa: BLE001 - puuttuva solmu
                continue
        elif o.is_relation() and o.tags.get("route") == "hiking":
            relations.append(
                {"id": o.id, "tags": {t.k: t.v for t in o.tags}, "ways": [m.ref for m in o.members if m.type == "w"]}
            )
    return relations, ways


def main(argv=None):
    a = argv or sys.argv[1:]
    rel, ways = read_pbf(a[0])
    fc = build(rel, ways)
    out = Path(a[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    km = sum(f["properties"]["pituus"] for f in fc["features"])
    print(json.dumps({"reittejä": len(fc["features"]), "km": round(km), "tavua": out.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()
