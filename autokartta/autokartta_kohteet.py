"""Autokartta: nopeusvalvontakamerat ja levähdysalueet OpenStreetMapista (sopimus suni.autokartta.kohteet/1).

Käyttö:
    python3 autokartta/autokartta_kohteet.py out/kohteet.geojson                 # hakee Overpassista
    python3 autokartta/autokartta_kohteet.py out/kohteet.geojson --osm haku.json # valmis Overpass-vastaus (testit)

Tulos on GeoJSON FeatureCollection, jossa jokainen kohde on Point:
  - laji "nopeuskamera": highway=speed_camera, enforcement=maxspeed (solmu) tai enforcement=maxspeed-relaation
    device-/from-jäsen. Kaksoiskappaleet (sama paikka 5 desimaalilla) pois. suunta = OSM:n direction asteina, jos annettu.
  - laji "levahdysalue" (highway=rest_area) tai "huoltoalue" (highway=services). Solmu tai alueen keskipiste.
    Palvelut omista tageista ja 250 m:n säteellä olevista OSM-kohteista (WC, polttoaine, ruokailu).
Riippuvuudet: vain standardikirjasto.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "suni.autokartta.kohteet/1"
ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"
PALVELU_SADE_M = 250
SAMA_ALUE_M = 120

QUERY = """[out:json][timeout:240];
area["ISO3166-1"="FI"][admin_level=2]->.fi;
(
  node["highway"="speed_camera"](area.fi);
  node["enforcement"="maxspeed"](area.fi);
)->.c;
relation["enforcement"="maxspeed"](area.fi)->.r;
node(r.r)->.rn;
nwr["highway"~"^(rest_area|services)$"](area.fi)->.p;
nwr["amenity"~"^(toilets|fuel|restaurant|fast_food|cafe)$"](area.fi)->.a;
(.c; .r; .rn; .p; .a;);
out body center qt;"""

MIRRORS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

PALVELU = {"toilets": "wc", "fuel": "polttoaine", "restaurant": "ruoka", "fast_food": "ruoka", "cafe": "kahvila"}
JARJESTYS = ["wc", "polttoaine", "ruoka", "kahvila"]


def hae_overpass(rounds: int = 3) -> dict:
    """Overpass on välillä ruuhkainen (429/502/504): kolme kierrosta peilien läpi, tauko välissä."""
    last = None
    body = urllib.parse.urlencode({"data": QUERY}).encode()
    for r in range(rounds):
        if r:
            time.sleep(30 * r)
        for url in MIRRORS:
            try:
                req = urllib.request.Request(url, data=body, headers={"User-Agent": "suni-data/autokartta"})
                with urllib.request.urlopen(req, timeout=300) as res:
                    data = json.load(res)
                if not isinstance(data.get("elements"), list):
                    raise ValueError("ei elements-kenttää")
                return data
            except Exception as e:  # noqa: BLE001 - kaikki virheet -> seuraava peili
                last = e
                print(f"{url}: {e}", file=sys.stderr)
    raise RuntimeError(f"Overpass ei vastannut: {last}")


def etaisyys(lat1, lon1, lat2, lon2) -> float:
    r = math.radians
    a = math.sin(r(lat2 - lat1) / 2) ** 2 + math.cos(r(lat1)) * math.cos(r(lat2)) * math.sin(r(lon2 - lon1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(a)))


def paikka(el: dict):
    if "lat" in el and "lon" in el:
        return el["lat"], el["lon"]
    c = el.get("center")
    if c:
        return c["lat"], c["lon"]
    return None


def suunta(tags: dict):
    for k in ("direction", "camera:direction"):
        try:
            d = float(tags.get(k, ""))
        except ValueError:
            continue
        if math.isfinite(d):
            return round(d % 360)
    return None


def piste(lat, lon):
    return {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}


def kamerat(elements: list) -> list:
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    out, seen = [], set()

    def add(oid, lat, lon, tags):
        key = (round(lat, 5), round(lon, 5))
        if key in seen:
            return
        seen.add(key)
        p = {"laji": "nopeuskamera", "osm": oid}
        d = suunta(tags or {})
        if d is not None:
            p["suunta"] = d
        out.append({"type": "Feature", "geometry": piste(lat, lon), "properties": p})

    for e in elements:
        if e["type"] == "node" and e.get("tags", {}).get("highway") == "speed_camera":
            add(f"node/{e['id']}", e["lat"], e["lon"], e.get("tags"))
    for e in elements:
        if e["type"] != "relation" or e.get("tags", {}).get("enforcement") != "maxspeed":
            continue
        ms = e.get("members", [])
        m = next((x for x in ms if x["type"] == "node" and x.get("role") == "device"), None) or next(
            (x for x in ms if x["type"] == "node" and x.get("role") == "from"), None
        )
        n = m and nodes.get(m["ref"])
        if n:
            add(f"relation/{e['id']}", n["lat"], n["lon"], n.get("tags"))
    for e in elements:
        if e["type"] == "node" and e.get("tags", {}).get("enforcement") == "maxspeed":
            add(f"node/{e['id']}", e["lat"], e["lon"], e.get("tags"))
    return out


def levahdysalueet(elements: list) -> list:
    palvelut = []
    for e in elements:
        a = e.get("tags", {}).get("amenity")
        p = paikka(e)
        if a in PALVELU and p:
            palvelut.append((p[0], p[1], PALVELU[a]))
    alueet = []
    # Alueet (way/relation) ensin, jotta saman paikan solmu jää pois kaksoiskappaleena.
    for e in sorted(elements, key=lambda x: x["type"] == "node"):
        tags = e.get("tags", {})
        hw = tags.get("highway")
        if hw not in ("rest_area", "services"):
            continue
        p = paikka(e)
        if not p:
            continue
        lat, lon = p
        if any(etaisyys(lat, lon, a["_lat"], a["_lon"]) < SAMA_ALUE_M for a in alueet):
            continue
        omat = set()
        if tags.get("toilets") == "yes":
            omat.add("wc")
        if tags.get("fuel") == "yes":
            omat.add("polttoaine")
        if tags.get("restaurant") == "yes" or tags.get("food") == "yes":
            omat.add("ruoka")
        for plat, plon, laji in palvelut:
            if abs(plat - lat) < 0.003 and abs(plon - lon) < 0.006 and etaisyys(lat, lon, plat, plon) <= PALVELU_SADE_M:
                omat.add(laji)
        props = {"laji": "levahdysalue" if hw == "rest_area" else "huoltoalue", "osm": f"{e['type']}/{e['id']}"}
        nimi = tags.get("name:fi") or tags.get("name")
        if nimi:
            props["nimi"] = nimi.strip()[:80]
        if omat:
            props["palvelut"] = [x for x in JARJESTYS if x in omat]
        alueet.append({"type": "Feature", "geometry": piste(lat, lon), "properties": props, "_lat": lat, "_lon": lon})
    for a in alueet:
        del a["_lat"], a["_lon"]
    return alueet


def build(osm: dict, now: datetime | None = None) -> dict:
    els = osm["elements"]
    feats = kamerat(els) + levahdysalueet(els)
    for i, f in enumerate(feats, 1):
        f["id"] = i
    return {
        "type": "FeatureCollection",
        "schema": SCHEMA,
        "attribution": ATTRIBUTION,
        "generated": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "features": feats,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--osm", help="valmis Overpass-vastaus (JSON)")
    a = ap.parse_args(argv)
    osm = json.loads(Path(a.osm).read_text(encoding="utf-8")) if a.osm else hae_overpass()
    fc = build(osm)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = {}
    for f in fc["features"]:
        n[f["properties"]["laji"]] = n.get(f["properties"]["laji"], 0) + 1
    print(", ".join(f"{k} {v}" for k, v in sorted(n.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
