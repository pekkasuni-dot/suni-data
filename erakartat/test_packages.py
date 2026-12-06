import unittest
from packages import slugify, clean_name, parse_overpass, parse_geojson, simplify_ring, build_manifest, merge_dem, PAD


class T(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify("Pallas-Yllästunturi"), "pallas-yllastunturi")
        self.assertEqual(slugify("Hämeenkangas"), "hameenkangas")
        self.assertEqual(slugify("Åland Ö"), "aland-o")

    def test_clean_name(self):
        self.assertEqual(clean_name("Nuuksion kansallispuisto"), "Nuuksion")
        self.assertEqual(clean_name("Nuuksio"), "Nuuksio")

    def test_parse_merges_same_name_and_pads(self):
        data = {"elements": [
            {"tags": {"name": "Oulangan kansallispuisto"}, "bounds": {"minlon": 28, "minlat": 66, "maxlon": 29, "maxlat": 66.5}},
            {"tags": {"name": "Oulangan kansallispuisto"}, "bounds": {"minlon": 28.5, "minlat": 66.2, "maxlon": 29.5, "maxlat": 67}},
            {"tags": {"name": "Pasvik", "operator": "Statens naturoppsyn"}, "bounds": {"minlon": 29, "minlat": 69, "maxlon": 30, "maxlat": 69.5}},
            {"tags": {"name": "Ei rajoja kansallispuisto"}},
            {"tags": {}, "bounds": {"minlon": 1, "minlat": 1, "maxlon": 2, "maxlat": 2}},
        ]}
        out = parse_overpass(data)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["bbox"], [round(28 - PAD, 4), round(66 - PAD, 4), round(29.5 + PAD, 4), round(67 + PAD, 4)])

    def test_manifest_skips_unbuilt(self):
        pk = [{"id": "a", "slug": "a", "name": "A", "bbox": [1, 2, 3, 4]}, {"id": "b", "slug": "b", "name": "B", "bbox": [1, 2, 3, 4]}]
        m = build_manifest(pk, {"a": {"bytes": 5, "sha256": "x", "file": "a-2026.pmtiles"}}, "2026", "https://h/")
        self.assertEqual([p["id"] for p in m["packages"]], ["a"])
        self.assertEqual(m["packages"][0]["url"], "https://h/packages/a-2026.pmtiles")

    def test_merge_dem_adds_only_built(self):
        m = {"packages": [{"id": "a", "bytes": 1}, {"id": "b", "bytes": 2}]}
        r = merge_dem(m, {"a": {"bytes": 7, "sha256": "z", "file": "a-dem-2026.pmtiles"}}, "https://h/")
        self.assertEqual(r["packages"][0]["dem"], {"bytes": 7, "sha256": "z", "url": "https://h/packages/a-dem-2026.pmtiles"})
        self.assertNotIn("dem", r["packages"][1])

    def test_simplify_ring_drops_collinear_points(self):
        ring = [[0, 0], [1, 0.00001], [2, 0], [2, 2], [0, 2], [0, 0]]
        r = simplify_ring(ring, 0.001)
        self.assertEqual(r[0], r[-1])
        self.assertLess(len(r), len(ring))

    def test_parse_geojson(self):
        sq = [[24, 60], [25, 60], [25, 61], [24, 61], [24, 60]]
        sq2 = [[26, 62], [27, 62], [27, 63], [26, 63], [26, 62]]
        data = {"features": [
            {"properties": {"name": "Nuuksion kansallispuisto"}, "geometry": {"type": "Polygon", "coordinates": [sq]}},
            {"properties": {"name": "Nuuksion kansallispuisto"}, "geometry": {"type": "MultiPolygon", "coordinates": [[sq2]]}},
            {"properties": {"name": "Pasvik", "operator": "X"}, "geometry": {"type": "Polygon", "coordinates": [sq]}},
            {"properties": {"name": "Reitti kansallispuisto"}, "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}},
        ]}
        out = parse_geojson(data)
        self.assertEqual(len(out), 1)
        p = out[0]
        self.assertEqual(p["name"], "Nuuksion kansallispuisto")
        self.assertEqual(len(p["geometry"]["coordinates"]), 2)
        self.assertEqual(p["bbox"], [round(24 - PAD, 4), round(60 - PAD, 4), round(27 + PAD, 4), round(63 + PAD, 4)])

    def test_attach_geometry(self):
        import tempfile, os, json as j
        d = tempfile.mkdtemp()
        sq = [[24, 60], [25, 60], [25, 61], [24, 61], [24, 60]]
        j.dump({"features": [{"geometry": {"type": "Polygon", "coordinates": [sq]}}]}, open(os.path.join(d, "5.json"), "w"))
        pk = [{"id": "a", "rels": [5, 6], "bbox": [0, 0, 1, 1]}, {"id": "b", "rels": [7], "bbox": [0, 0, 1, 1]}]
        from packages import attach_geometry
        out = attach_geometry(pk, d)
        self.assertEqual(out[0]["bbox"], [round(24 - PAD, 4), round(60 - PAD, 4), round(25 + PAD, 4), round(61 + PAD, 4)])
        self.assertIn("geometry", out[0])
        self.assertNotIn("geometry", out[1])

    def test_parse_syke(self):
        sq = [[24, 60], [25, 60], [25, 61], [24, 61], [24, 60]]
        mk = lambda nm, ty: {"properties": {"nimi": nm, "tyyppilyhenne": ty}, "geometry": {"type": "MultiPolygon", "coordinates": [[sq]]}}
        from packages import parse_syke
        out = parse_syke({"features": [mk("Nuuksion kansallispuisto", "KPU"), mk("Nuuksion kansallispuisto", "KPU"), mk("Muu alue", "ESA")]})
        out += parse_syke({"features": [mk("Selkämeren kansallispuisto (Rauman kaupunki)", "KPU"), mk("Kevon luonnonpuisto", "XYZ"), mk("Vätsärin erämaa", "EMA")]})
        out = [o for o in out if "luonnonpuisto" not in o["name"]] + [o for o in out if "luonnonpuisto" in o["name"]]
        self.assertIn("Kevon luonnonpuisto", [o["name"] for o in out])
        self.assertIn("Vätsärin erämaa", [o["name"] for o in out])
        out = [o for o in out if "luonnonpuisto" not in o["name"] and "erämaa" not in o["name"]]
        self.assertEqual(out[0]["label"], [24.5, 60.5])
        self.assertEqual([p["name"] for p in out], ["Nuuksion kansallispuisto", "Selkämeren kansallispuisto"])
        self.assertEqual(len(out[0]["geometry"]["coordinates"]), 2)


if __name__ == "__main__":
    unittest.main()
