"""Kohdeputki: OSM + Lipas -> yksi kohdekanta (GeoJSON).

Käyttö:
    python pipeline/kohteet.py --osm osm.geojsonseq --lipas lipas/ --out out/

OSM-syöte on joko `osmium export -f geojsonseq` -tuloste tai Overpassin JSON
(prototyypin koehaku). Lipas-syöte on hakemisto, jossa on tyypeittäin
tiedostot t302.jsonl, t301.jsonl, t206.jsonl ja t204.jsonl (yksi API v2 -kohde per rivi).

Tuloste:
    kohteet.geojson   FeatureCollection, pisteet WGS84
    kohteet-stats.json  määrät lajeittain ja lähteittäin

Lisenssi: yhdistetty kanta on ODbL (OSM) ja sisältää Lipaksen CC BY 4.0 -dataa.
Jokaisessa kohteessa on `src` (osm/lipas/osm+lipas), jotta alkuperä säilyy.
Vain standardikirjasto: ajetaan sellaisenaan Actionsissa ja paikallisesti.
"""

from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

# ---------------------------------------------------------------- luokittelu

KINDS = ("autiotupa", "varaustupa", "paivatupa", "kota", "laavu", "katos", "tulipaikka", "lintutorni", "nakotorni")
TOWER_KINDS = {"lintutorni", "nakotorni"}
HUT_KINDS = {"autiotupa", "varaustupa", "paivatupa"}

# Lajit, jotka voivat olla sama kohde kahdessa lähteessä (eri luokittelu).
COMPATIBLE = {
    "autiotupa": HUT_KINDS,
    "varaustupa": HUT_KINDS,
    "paivatupa": HUT_KINDS | {"kota"},
    "kota": {"kota", "laavu", "paivatupa", "katos"},
    "laavu": {"laavu", "kota", "katos"},
    "katos": {"katos", "laavu", "kota", "tulipaikka"},
    "tulipaikka": {"tulipaikka", "katos"},
    # Sama torni voi olla lähteissä eri lajina (Lipaksen luontotorni, OSM:n näkötorni).
    "lintutorni": TOWER_KINDS,
    "nakotorni": TOWER_KINDS,
}
# Yhdistämisetäisyys metreinä lajin mukaan (tuvat sijoitettu usein epätarkemmin).
MATCH_M = {"autiotupa": 300, "varaustupa": 300, "paivatupa": 250}
DEFAULT_MATCH_M = 120

# Datasopimus (päätös 126): docs/sopimukset/erakartat/kohteet.md
SCHEMA = "suni.erakartat.kohteet/1"


def _name(tags: dict) -> str:
    return (tags.get("name") or tags.get("name:fi") or "").strip()


def _has(name: str, *words: str) -> bool:
    n = name.lower()
    return any(w in n for w in words)


def hut_kind_from_name(name: str, reservation: str | None = None) -> str:
    if reservation == "required" or _has(name, "varaus", "vuokra"):
        return "varaustupa"
    if _has(name, "päivätupa", "paivatupa"):
        return "paivatupa"
    return "autiotupa"


# ---------------------------------------------------------------- tornit (5.11.2026)
# Selvitys (docs/tornit-selvitys.md): `bird_hide=*`-alatagia ei käytetä Suomessa (437/438 ilman), joten lintutornia ja
# maatasoista piilokojua ei voi erottaa tagilla: kaikki `leisure=bird_hide` = lintutorni. 271 lintutornia on merkitty
# vain näkötorniksi tai näköalapaikaksi, joten nimi ratkaisee lajin, kun kohde on torni tai näköalapaikka.
BIRD_NAME = re.compile(r"lintu|fågel|bird", re.I)
VIEW_NAME = re.compile(r"näkötorni|näköalatorni|utsiktstorn|observation tower|lookout tower", re.I)


def classify_tower(tags: dict) -> str | None:
    """Lintu- tai näkötorni, tai None. Hirvitornit, mastot, vesitornit ym. muut tornit eivät ole mukana."""
    if tags.get("amenity") == "hunting_stand":
        return None
    tt = tags.get("tower:type")
    bird_hide = tags.get("leisure") == "bird_hide"
    if tt and tt != "observation" and not bird_hide:
        return None  # tietoliikenne-, valaisin-, kellotorni ym.
    if tags.get("man_made") in ("mast", "water_tower", "lighthouse", "chimney", "communications_tower") and not bird_hide:
        return None
    name = _name(tags)
    towerish = tt == "observation" or tags.get("man_made") == "tower" or tags.get("tourism") == "viewpoint"
    if bird_hide or (towerish and BIRD_NAME.search(name)):
        return "lintutorni"
    if tt == "observation":
        return "nakotorni"
    if towerish and VIEW_NAME.search(name):
        return "nakotorni"  # torni merkitty vain näköalapaikaksi tai torniksi, nimi kertoo lajin
    return None


def classify_osm(tags: dict) -> str | None:
    """Palauttaa lajin tai None, jos kohde ei kuulu sovellukseen. Vanhat lajit ensin, joten tornisäännöt eivät muuta
    aiemmin luokiteltuja kohteita (esim. lintutornin yhteydessä oleva laavu pysyy laavuna)."""
    return _classify_osm_v1(tags) or classify_tower(tags)


def _classify_osm_v1(tags: dict) -> str | None:
    name = _name(tags)
    if tags.get("tourism") in ("wilderness_hut", "alpine_hut"):
        return hut_kind_from_name(name, tags.get("reservation"))
    if tags.get("leisure") == "firepit":
        return "tulipaikka"
    if tags.get("amenity") != "shelter":
        return None
    st = tags.get("shelter_type")
    if st == "lean_to":
        return "kota" if _has(name, "kota", "goahti", "kammi") else "laavu"
    if st == "basic_hut":
        if _has(name, "kota", "goahti", "kammi"):
            return "kota"
        if _has(name, "tupa", "kämppä", "maja"):
            return hut_kind_from_name(name, tags.get("reservation"))
        return "kota" if not name else "katos"
    if st in ("picnic_shelter", "weather_shelter", "field_shelter", "rock_shelter"):
        return "kota" if _has(name, "kota", "goahti") else "katos"
    if st in (None, ""):
        # Tyypittömistä suojista mukaan vain nimen perusteella tunnistettavat:
        # nimettömissä on paljon bussikatoksia ja muuta.
        if _has(name, "laavu"):
            return "laavu"
        if _has(name, "kota", "goahti", "kammi"):
            return "kota"
        if _has(name, "tupa", "kämppä"):
            return hut_kind_from_name(name, tags.get("reservation"))
        return None
    return None


def classify_lipas(site: dict) -> str | None:
    code = site.get("type", {}).get("type-code")
    name = site.get("name", "")
    if code == 302:
        return hut_kind_from_name(name, "required" if site.get("reservations-link") else None)
    if code == 301:
        return "kota" if _has(name, "kota", "goahti", "kammi") else "laavu"
    if code == 206:
        return "katos" if _has(name, "katos", "keittokatos") else "tulipaikka"
    if code == 204:
        # Luontotorni: nimessä lintu -> lintutorni, muuten näkötorni (OSM-vastineen laji voittaa yhdistettäessä).
        return "lintutorni" if BIRD_NAME.search(name) else "nakotorni"
    return None


# ---------------------------------------------------------------- lukeminen


def _centroid(geom: dict) -> tuple[float, float] | None:
    t = geom.get("type")
    c = geom.get("coordinates")
    if t == "Point":
        return c[0], c[1]
    pts: list = []
    if t == "LineString":
        pts = c
    elif t == "Polygon":
        pts = c[0][:-1] if c and len(c[0]) > 1 else []
    elif t == "MultiPolygon":
        pts = [p for poly in c for p in poly[0][:-1]]
    if not pts:
        return None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def read_osm(path: Path):
    """Yields (osm_id, lon, lat, tags)."""
    text = path.read_text(encoding="utf-8")
    if text.lstrip().startswith("{") and '"elements"' in text[:2000]:
        for e in json.loads(text)["elements"]:
            if "lat" in e:
                lon, lat = e["lon"], e["lat"]
            elif "center" in e:
                lon, lat = e["center"]["lon"], e["center"]["lat"]
            else:
                continue
            yield f"{e['type'][0]}{e['id']}", lon, lat, e.get("tags", {})
        return
    for line in text.splitlines():
        line = line.strip().lstrip("\x1e")
        if not line:
            continue
        f = json.loads(line)
        c = _centroid(f.get("geometry") or {})
        if not c:
            continue
        props = dict(f.get("properties") or {})
        oid = props.pop("@id", None) or f.get("id") or ""
        oid = str(oid).replace("node/", "n").replace("way/", "w").replace("relation/", "r")
        yield oid, c[0], c[1], props


def read_lipas(folder: Path):
    for fn in sorted(folder.glob("t*.jsonl")):
        for line in fn.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            s = json.loads(line)
            if s.get("status") not in (None, "active", "out-of-service-temporarily"):
                continue
            try:
                lon, lat = s["location"]["geometries"]["features"][0]["geometry"]["coordinates"][:2]
            except (KeyError, IndexError, TypeError):
                continue
            yield s, lon, lat


# ---------------------------------------------------------------- yhdistäminen


def dist_m(lon1, lat1, lon2, lat2) -> float:
    k = math.cos(math.radians((lat1 + lat2) / 2))
    return 6371000 * math.hypot(math.radians(lat2 - lat1), math.radians(lon2 - lon1) * k)


class Grid:
    """Karkea ruudukko lähinaapurihakuun (~1 km ruudut)."""

    def __init__(self, cell_deg: float = 0.01):
        self.cell = cell_deg
        self.d: dict[tuple[int, int], list[int]] = defaultdict(list)

    def key(self, lon, lat):
        return int(math.floor(lon / (self.cell * 2))), int(math.floor(lat / self.cell))

    def add(self, i, lon, lat):
        self.d[self.key(lon, lat)].append(i)

    def near(self, lon, lat):
        kx, ky = self.key(lon, lat)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                yield from self.d.get((kx + dx, ky + dy), ())


def _norm(name: str) -> str:
    n = name.lower()
    n = re.sub(r"\b(autiotupa|päivätupa|varaustupa|vuokratupa|laavu|kota|tupa|tulentekopaikka|nuotiopaikka|lintutorni|näkötorni|näköalatorni|luontotorni|torni)\b", "", n)
    return re.sub(r"[^a-zåäö0-9]", "", n)


def osm_props(oid: str, tags: dict) -> dict:
    p = {"osm": oid}
    keep = {
        "fireplace": "tulisija",
        "capacity": "paikkoja",
        "fee": "maksu",
        "reservation": "varaus",
        "website": "www",
        "url": "www",
        "operator": "yllapitaja",
        "toilets": "wc",
        "drinking_water": "vesi",
        "access": "paasy",
    }
    for k, v in keep.items():
        if tags.get(k) and v not in p:
            p[v] = tags[k]
    return p


def build(osm_iter, lipas_iter, era_iter=()):
    feats: list[dict] = []
    grid = Grid()
    stats = Counter()

    for oid, lon, lat, tags in osm_iter:
        kind = classify_osm(tags)
        if not kind:
            stats["osm_ohitettu"] += 1
            continue
        props = {"laji": kind, "nimi": _name(tags), "src": "osm", **osm_props(oid, tags)}
        feats.append({"lon": lon, "lat": lat, "p": props})
        grid.add(len(feats) - 1, lon, lat)
        stats["osm_mukana"] += 1

    for site, lon, lat in lipas_iter:
        kind = classify_lipas(site)
        if not kind:
            continue
        stats["lipas"] += 1
        name = site.get("name", "")
        lim = MATCH_M.get(kind, DEFAULT_MATCH_M)
        best, best_score = None, None
        for i in grid.near(lon, lat):
            f = feats[i]
            if "lipas" in f["p"] or f["p"]["laji"] not in COMPATIBLE[kind]:
                continue
            d = dist_m(lon, lat, f["lon"], f["lat"])
            same_name = bool(_norm(name)) and _norm(name) == _norm(f["p"]["nimi"])
            # Sama nimi sallii pidemmän etäisyyden (tupa piirretty eri kohtaan).
            if d > (lim * 2 if same_name else lim):
                continue
            score = d - (1000 if same_name else 0)
            if best_score is None or score < best_score:
                best, best_score = i, score
        lipas_p = {"lipas": site.get("lipas-id")}
        if site.get("www"):
            lipas_p["www"] = site["www"]
        if site.get("comment"):
            lipas_p["lisatieto"] = site["comment"][:300]
        if best is not None:
            p = feats[best]["p"]
            p["src"] = "osm+lipas"
            for k, v in lipas_p.items():
                p.setdefault(k, v)
            # Tornit: lintutornin tieto kummasta tahansa lähteestä voittaa (OSM:ssä usein nimetön tower:type=observation,
            # Lipaksessa "X:n lintutorni"; käyttäjän puhelintesti 5.11.: "Veteraanimajan lintutorni" näkyi näkötornina).
            if p["laji"] == "nakotorni" and kind == "lintutorni":
                p["laji"] = "lintutorni"
                stats["torni_lintutorniksi_lipaksesta"] += 1
            if not p["nimi"] and name:
                p["nimi"] = name
            stats["yhdistetty"] += 1
        else:
            feats.append({"lon": lon, "lat": lat, "p": {"laji": kind, "nimi": name, "src": "lipas", **lipas_p}})
            stats["lipas_uusi"] += 1

    # Eräluvat.fi (Metsähallituksen varattavat vuokratuvat): liitetään lähimpään tupaan tai lisätään uutena.
    for h in era_iter:
        lon, lat, name = h["lon"], h["lat"], h["nimi"]
        best, best_score = None, None
        for i in grid.near(lon, lat):
            f = feats[i]
            if "era" in f["p"] or f["p"]["laji"] not in COMPATIBLE["varaustupa"] | {"kota"}:
                continue
            d = dist_m(lon, lat, f["lon"], f["lat"])
            same_name = bool(_norm(name)) and _norm(name) == _norm(f["p"]["nimi"])
            if d > (1500 if same_name else 400):
                continue
            score = d - (5000 if same_name else 0)
            if best_score is None or score < best_score:
                best, best_score = i, score
        if best is not None:
            p = feats[best]["p"]
            p["laji"] = "varaustupa"
            p["varaus"] = "required"
            p["era"] = h["url"]
            p["src"] = p["src"] + "+era" if "era" not in p["src"] else p["src"]
            if not p["nimi"]:
                p["nimi"] = name
            stats["era_yhdistetty"] += 1
        else:
            feats.append({"lon": lon, "lat": lat, "p": {"laji": "varaustupa", "nimi": name, "src": "era", "varaus": "required", "era": h["url"]}})
            grid.add(len(feats) - 1, lon, lat)
            stats["era_uusi"] += 1

    fc = {
        "type": "FeatureCollection",
        "schema": SCHEMA,
        "attribution": "© OpenStreetMap contributors (ODbL); Lipas, Jyväskylän yliopisto (CC BY 4.0); Eräluvat.fi, Metsähallitus",
        "features": [
            {
                "type": "Feature",
                "id": n,
                "geometry": {"type": "Point", "coordinates": [round(f["lon"], 6), round(f["lat"], 6)]},
                "properties": f["p"],
            }
            for n, f in enumerate(feats, 1)
        ],
    }
    by_kind = Counter(f["p"]["laji"] for f in feats)
    by_src = Counter(f["p"]["src"] for f in feats)
    stats_out = {
        "yhteensa": len(feats),
        "lajeittain": dict(sorted(by_kind.items())),
        "lahteittain": dict(sorted(by_src.items())),
        "kasittely": dict(stats),
    }
    return fc, stats_out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--osm", required=True, type=Path)
    ap.add_argument("--lipas", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--era", type=Path, help="pipeline/eraluvat.py:n tuottama era.json")
    a = ap.parse_args(argv)
    era = json.loads(a.era.read_text(encoding="utf-8")) if a.era and a.era.exists() else []
    fc, stats = build(read_osm(a.osm), read_lipas(a.lipas), era)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "kohteet.geojson").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (a.out / "kohteet-stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
