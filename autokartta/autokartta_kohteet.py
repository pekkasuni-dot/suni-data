"""Autokartta: nopeusvalvontakamerat ja levähdysalueet OpenStreetMapista (sopimus suni.autokartta.kohteet/1).

Käyttö:
    python3 autokartta/autokartta_kohteet.py out/kohteet.geojson                 # hakee Overpassista
    python3 autokartta/autokartta_kohteet.py out/kohteet.geojson --osm haku.json # valmis Overpass-vastaus (testit)

Tulos on GeoJSON FeatureCollection, jossa jokainen kohde on Point:
  - laji "nopeuskamera": highway=speed_camera, enforcement=maxspeed (solmu) tai enforcement=maxspeed-relaation
    device-/from-jäsen. Kaksoiskappaleet (sama paikka 5 desimaalilla) pois. suunta = OSM:n direction asteina, jos annettu.
    ajosuunta = valvottu kulkusuunta relaation from -> to/device -jäsenistä. rajoitus = kameran tai relaation maxspeed,
    muuten lähimmän (enintään 35 m) maxspeed-tien rajoitus.
  - laji "levahdysalue" (highway=rest_area) tai "huoltoalue" (highway=services). Solmu tai alueen keskipiste.
    Palvelut omista tageista ja 250 m:n säteellä olevista OSM-kohteista (WC, polttoaine, ruokailu).
  - laji "huoltoasema" (amenity=fuel): nimi, ketju (brand), aukiolo (opening_hours). Ei hintoja.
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
(.c; .rn;)->.cams;
way(around.cams:35)["highway"]["maxspeed"]->.w;
nwr["highway"~"^(rest_area|services)$"](area.fi)->.p;
nwr["amenity"~"^(toilets|fuel|restaurant|fast_food|cafe)$"](area.fi)->.a;
(.c; .r; .rn; .p; .a;);
out body center qt;
.w out tags geom qt;"""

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


def suuntima(lat1, lon1, lat2, lon2) -> float:
    r = math.radians
    y = math.sin(r(lon2 - lon1)) * math.cos(r(lat2))
    x = math.cos(r(lat1)) * math.sin(r(lat2)) - math.sin(r(lat1)) * math.cos(r(lat2)) * math.cos(r(lon2 - lon1))
    return (math.degrees(math.atan2(y, x)) + 360) % 360


RAJOITUS_ALUE = {"fi:urban": 50, "fi:rural": 80, "fi:motorway": 120}


def rajoitus(v):
    """OSM maxspeed -> km/h tai None ("80", "80 km/h", "FI:urban"; "none", "signals", mph -> None)."""
    if v is None:
        return None
    v = str(v).strip().lower()
    if v in RAJOITUS_ALUE:
        return RAJOITUS_ALUE[v]
    if v.endswith("mph"):
        return None
    v = v.replace("km/h", "").strip()
    if v.isdigit() and 5 <= int(v) <= 140:
        return int(v)
    return None


def _seg_etaisyys(lat, lon, a, b) -> float:
    """Pisteen etäisyys janasta a-b (m), tasoprojektio (lyhyet välit)."""
    kx = 111320 * math.cos(math.radians(lat))
    ky = 110574
    ax, ay = (a["lon"] - lon) * kx, (a["lat"] - lat) * ky
    bx, by = (b["lon"] - lon) * kx, (b["lat"] - lat) * ky
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx, ay + t * dy)


def tien_rajoitus(lat, lon, tiet, max_m=35.0):
    """Lähimmän maxspeed-tien rajoitus enintään max_m päässä. tiet = [(bbox, geometria, rajoitus)] (ks. tiet_indeksiin)."""
    best = None
    for (s, w, n, e), g, lim in tiet:
        if not (s - 0.0005 <= lat <= n + 0.0005 and w - 0.001 <= lon <= e + 0.001):
            continue
        d = min(_seg_etaisyys(lat, lon, g[i], g[i + 1]) for i in range(len(g) - 1))
        if d <= max_m and (best is None or d < best[0]):
            best = (d, lim)
    return best[1] if best else None


def tiet_indeksiin(elements: list) -> list:
    out = []
    for e in elements:
        g = e.get("geometry") or []
        lim = rajoitus(e.get("tags", {}).get("maxspeed"))
        if e["type"] != "way" or len(g) < 2 or lim is None:
            continue
        lats = [p["lat"] for p in g]
        lons = [p["lon"] for p in g]
        out.append(((min(lats), min(lons), max(lats), max(lons)), g, lim))
    return out


def piste(lat, lon):
    return {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]}


def kamerat(elements: list) -> list:
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    tiet = tiet_indeksiin(elements)
    out, seen = [], set()

    def add(oid, lat, lon, tags, rel_tags=None, ajosuunta=None):
        key = (round(lat, 5), round(lon, 5))
        if key in seen:
            return
        seen.add(key)
        p = {"laji": "nopeuskamera", "osm": oid}
        d = suunta(tags or {})
        if d is not None:
            p["suunta"] = d
        if ajosuunta is not None:
            p["ajosuunta"] = round(ajosuunta) % 360
        lim = rajoitus((tags or {}).get("maxspeed")) or rajoitus((rel_tags or {}).get("maxspeed")) or tien_rajoitus(lat, lon, tiet)
        if lim is not None:
            p["rajoitus"] = lim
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
            # Valvottu kulkusuunta: from -> to (tai from -> device).
            role = {}
            for x in ms:
                if x["type"] == "node" and x.get("role") in ("from", "to", "device") and x["ref"] in nodes:
                    role.setdefault(x["role"], nodes[x["ref"]])
            a, b = role.get("from"), role.get("to") or role.get("device")
            ajo = None
            if a and b and etaisyys(a["lat"], a["lon"], b["lat"], b["lon"]) > 10:
                ajo = suuntima(a["lat"], a["lon"], b["lat"], b["lon"])
            add(f"relation/{e['id']}", n["lat"], n["lon"], n.get("tags"), e.get("tags"), ajo)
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


def huoltoasemat(elements: list) -> list:
    out = []
    # Tiedoiltaan rikkain ensin (nimi tai ketju), jotta kaksoiskappaleista jää se.
    rikas = lambda x: not (x.get("tags", {}).get("name") or x.get("tags", {}).get("brand"))  # noqa: E731
    for e in sorted(elements, key=lambda x: (rikas(x), x["type"] == "node")):
        tags = e.get("tags", {})
        if tags.get("amenity") != "fuel":
            continue
        p = paikka(e)
        if not p:
            continue
        lat, lon = p
        if any(etaisyys(lat, lon, a["_lat"], a["_lon"]) < 50 for a in out):
            continue
        props = {"laji": "huoltoasema", "osm": f"{e['type']}/{e['id']}"}
        nimi = (tags.get("name:fi") or tags.get("name") or tags.get("brand") or "").strip()
        if nimi:
            props["nimi"] = nimi[:80]
        if tags.get("brand"):
            props["ketju"] = tags["brand"].strip()[:40]
        if tags.get("opening_hours"):
            props["aukiolo"] = tags["opening_hours"].strip()[:120]
        out.append({"type": "Feature", "geometry": piste(lat, lon), "properties": props, "_lat": lat, "_lon": lon})
    for a in out:
        del a["_lat"], a["_lon"]
    return out


def build(osm: dict, now: datetime | None = None) -> dict:
    els = osm["elements"]
    feats = kamerat(els) + levahdysalueet(els) + huoltoasemat(els)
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
    cams = [f["properties"] for f in fc["features"] if f["properties"]["laji"] == "nopeuskamera"]
    lim = sum(1 for c in cams if "rajoitus" in c)
    ajo = sum(1 for c in cams if "ajosuunta" in c)
    print(", ".join(f"{k} {v}" for k, v in sorted(n.items())) + f"; kameroista rajoitus {lim}, ajosuunta {ajo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
