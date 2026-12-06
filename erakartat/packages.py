"""Retkialuepaketit: kansallispuistojen rajaukset OSM:stä -> pakettilista ja manifesti.

Käyttö:
  python3 pipeline/packages.py parse overpass.json > packages.json
  python3 pipeline/packages.py manifest packages.json built.json BUILD_DATE BASE_URL > manifest.json
"""
import json
import re
import sys
import unicodedata

PAD = 0.01  # asteina: bbox-listan reunavara
# Datasopimus (päätös 126): docs/sopimukset/erakartat/paketit.md (manifesti, myös dem-kentät)
SCHEMA = "suni.erakartat.paketit/1"
SIMPLIFY = 0.0008  # asteina (~90 m): rajauksen yksinkertaistus


def slugify(name):
    s = name.lower().replace("ä", "a").replace("ö", "o").replace("å", "a")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def clean_name(name):
    n = name.strip()
    n = re.sub(r"\s+kansallispuisto$", "", n, flags=re.I)
    return n


def _dp(points, eps):
    """Douglas-Peucker (iteratiivinen); points = [[x, y], ...]."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        d2 = dx * dx + dy * dy
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            x, y = points[i]
            if d2 == 0:
                dist = ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
            else:
                dist = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / d2**0.5
            if dist > best:
                best, idx = dist, i
        if best > eps:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [p for p, k in zip(points, keep) if k]


def simplify_ring(ring, eps=SIMPLIFY):
    r = _dp([[round(x, 5), round(y, 5)] for x, y in ring], eps)
    if r[0] != r[-1]:
        r.append(r[0])
    return r if len(r) >= 4 else None


def polygons_of(geom):
    """Geometria -> lista polygoneja ([rengas, reikä, ...]); muut tyypit ohitetaan."""
    if not geom:
        return []
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return list(geom["coordinates"])
    return []


def simplify_polygons(polys, eps=SIMPLIFY):
    out = []
    for poly in polys:
        rings = [simplify_ring(r, eps) for r in poly]
        if rings and rings[0]:
            out.append([r for r in rings if r])
    return out


def _ring_centroid(ring):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        c = x1 * y2 - x2 * y1
        a += c
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
    if abs(a) < 1e-12:
        xs = [x for x, _ in ring]
        ys = [y for _, y in ring]
        return [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]
    return [cx / (3 * a), cy / (3 * a)]


def _ring_area(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:]))) / 2


def label_point(polys):
    """Suurimman osa-alueen painopiste (karttamerkin paikka)."""
    big = max(polys, key=lambda poly: _ring_area(poly[0]))
    x, y = _ring_centroid(big[0])
    return [round(x, 4), round(y, 4)]


def bbox_of(polys):
    xs = [x for poly in polys for ring in poly for x, _ in ring]
    ys = [y for poly in polys for ring in poly for _, y in ring]
    return [min(xs), min(ys), max(xs), max(ys)]


def parse_geojson(data):
    """Overpass [out:geojson] -> [{id, slug, name, bbox, geometry}], samannimiset yhdistetään."""
    by = {}
    for f in data.get("features", []):
        tags = f.get("properties") or {}
        if not is_finnish(tags):
            continue
        name = (tags.get("name:fi") or tags.get("name") or "").strip()
        polys = simplify_polygons(polys_of_feature(f))
        key = slugify(clean_name(name)) if name else ""
        if not key or not polys:
            continue
        if key in by:
            by[key]["polys"].extend(polys)
        else:
            by[key] = {"slug": key, "name": name, "polys": polys}
    out = []
    for key in sorted(by, key=lambda k: by[k]["name"]):
        v = by[key]
        w, s, e, n = bbox_of(v["polys"])
        out.append(
            {
                "id": key,
                "slug": key,
                "name": v["name"],
                "bbox": [round(w - PAD, 4), round(s - PAD, 4), round(e + PAD, 4), round(n + PAD, 4)],
                "geometry": {"type": "MultiPolygon", "coordinates": v["polys"]},
                "label": label_point(v["polys"]),
            }
        )
    return out


def polys_of_feature(f):
    return polygons_of(f.get("geometry"))


def is_finnish(tags):
    """Suomalainen kansallispuisto: nimi päättyy 'kansallispuisto' tai ylläpitäjä on Metsähallitus."""
    name = (tags.get("name:fi") or tags.get("name") or "").strip().lower()
    op = (tags.get("operator") or "").lower()
    return name.endswith("kansallispuisto") or "metsähallitus" in op or "metsahallitus" in op


def parse_overpass(data):
    """Overpass-vastaus (out bb tags) -> [{id, slug, name, bbox:[w,s,e,n]}], samannimiset yhdistetään."""
    by = {}
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        b = el.get("bounds")
        if not is_finnish(tags):
            continue
        name = tags.get("name:fi") or tags.get("name")
        if not b or not name:
            continue
        key = slugify(clean_name(name))
        if not key:
            continue
        w, s, e, n = b["minlon"], b["minlat"], b["maxlon"], b["maxlat"]
        if key in by:
            o = by[key]["bbox"]
            by[key]["bbox"] = [min(o[0], w), min(o[1], s), max(o[2], e), max(o[3], n)]
            by[key]["rels"].append(el.get("id"))
        else:
            by[key] = {"id": key, "slug": key, "name": name.strip(), "bbox": [w, s, e, n], "rels": [el.get("id")]}
    out = sorted(by.values(), key=lambda x: x["name"])
    for p in out:
        w, s, e, n = p["bbox"]
        p["bbox"] = [round(w - PAD, 4), round(s - PAD, 4), round(e + PAD, 4), round(n + PAD, 4)]
    return out


def parse_syke(data):
    """SYKEn WFS (Valtion omistama luonnonsuojelualue, KPU/KPM) -> paketit; samannimiset yhdistetään."""
    fake = {"features": []}
    for f in data.get("features", []):
        pr = f.get("properties") or {}
        nm = (pr.get("nimi") or "").strip()
        nm = re.sub(r"(?i)(kansallispuisto|luonnonpuisto|erämaa)\b.*$", r"\1", nm)  # esim. "... (Rauman kaupunki)" pois
        if pr.get("tyyppilyhenne") not in ("KPU", "KPM", "EMA") and not nm.lower().endswith(("luonnonpuisto", "erämaa")):
            continue
        if not nm:
            continue
        fake["features"].append({"properties": {"name": nm, "boundary": "national_park", "operator": "Metsähallitus"}, "geometry": f.get("geometry")})
    return parse_geojson(fake)


def attach_geometry(packages, geo_dir):
    """Liittää geo_dir/<relaatio-id>.json (Overpass geojson) -rajaukset paketteihin; puuttuva -> pysyy bbox:ina."""
    import os
    for p in packages:
        polys = []
        for rid in p.get("rels", []):
            f = os.path.join(geo_dir, f"{rid}.json")
            if not os.path.exists(f):
                continue
            try:
                data = json.load(open(f))
            except ValueError:
                continue
            for feat in data.get("features", []):
                polys.extend(simplify_polygons(polys_of_feature(feat)))
        if polys:
            w, s, e, n = bbox_of(polys)
            p["bbox"] = [round(w - PAD, 4), round(s - PAD, 4), round(e + PAD, 4), round(n + PAD, 4)]
            p["geometry"] = {"type": "MultiPolygon", "coordinates": polys}
            p["label"] = label_point(polys)
    return packages


def build_manifest(packages, built, version, base_url):
    """built: {slug: {"bytes": int, "sha256": str, "file": str}}."""
    items = []
    for p in packages:
        b = built.get(p["slug"])
        if not b:
            continue
        items.append(
            {
                "id": p["id"],
                "name": p["name"],
                "bbox": p["bbox"],
                "geometry": p.get("geometry"),
                "label": p.get("label"),
                "bytes": b["bytes"],
                "sha256": b["sha256"],
                "url": f"{base_url.rstrip('/')}/packages/{b['file']}",
            }
        )
    return {"schema": SCHEMA, "version": version, "maxzoom": 14, "packages": items}


def merge_dem(manifest, built, base_url):
    """Lisää jokaiseen manifestin pakettiin korkeusdata (dem), kun se on tehty.
    built: {id: {"bytes": int, "sha256": str, "file": str}}. Muut paketit jäävät ennalleen."""
    manifest.setdefault("schema", SCHEMA)
    for p in manifest["packages"]:
        b = built.get(p["id"])
        if b:
            p["dem"] = {"bytes": b["bytes"], "sha256": b["sha256"], "url": f"{base_url.rstrip('/')}/packages/{b['file']}"}
    return manifest


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "parse":
        data = json.load(open(sys.argv[2]))
        res = parse_geojson(data) if "features" in data else parse_overpass(data)
        print(json.dumps(res, ensure_ascii=False))
    elif cmd == "syke":
        print(json.dumps(parse_syke(json.load(open(sys.argv[2]))), ensure_ascii=False))
    elif cmd == "attach":
        # attach packages.json GEODIR -> päivitetty lista stdoutiin
        print(json.dumps(attach_geometry(json.load(open(sys.argv[2])), sys.argv[3]), ensure_ascii=False))
    elif cmd == "rels":
        for p in json.load(open(sys.argv[2])):
            print(*p.get("rels", []))
    elif cmd == "regions":
        # regions packages.json OUTDIR: kirjoittaa <id>.geojson jokaisesta paketista (pmtiles extract --region)
        import os
        os.makedirs(sys.argv[3], exist_ok=True)
        for p in json.load(open(sys.argv[2])):
            g = p.get("geometry") or {"type": "Polygon", "coordinates": [[[p["bbox"][0], p["bbox"][1]], [p["bbox"][2], p["bbox"][1]], [p["bbox"][2], p["bbox"][3]], [p["bbox"][0], p["bbox"][3]], [p["bbox"][0], p["bbox"][1]]]]}
            json.dump({"type": "Feature", "properties": {}, "geometry": g}, open(os.path.join(sys.argv[3], p["id"] + ".geojson"), "w"))
    elif cmd == "dem-merge":
        # dem-merge MANIFEST BUILT ORIGIN -> päivitetty manifesti stdoutiin
        print(json.dumps(merge_dem(json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4]), ensure_ascii=False, indent=1))
    elif cmd == "manifest":
        pk = json.load(open(sys.argv[2]))
        built = json.load(open(sys.argv[3]))
        print(json.dumps(build_manifest(pk, built, sys.argv[4], sys.argv[5]), ensure_ascii=False, indent=1))
