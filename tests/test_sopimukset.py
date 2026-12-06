"""Sopimustestit (päätös 126): pipelinen tuottama data vastaa docs/sopimukset/-kansion JSON Schemoja.

Ajo repon juuresta: python3 -m unittest discover -s tests -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "erakartat"))
sys.path.insert(0, str(ROOT / "tools"))

import kohteet  # noqa: E402
import packages  # noqa: E402
import routes  # noqa: E402
import tarkista  # noqa: E402

S = ROOT / "docs" / "sopimukset" / "erakartat"
SHA = "a" * 64


def schema(name):
    return tarkista.load_schema(S / f"{name}.schema.json")


def lipas(lid, code, name, lon, lat, **extra):
    s = {"lipas-id": lid, "name": name, "type": {"type-code": code}, "status": "active"}
    s.update(extra)
    return (s, lon, lat)


def sample_kohteet():
    osm = [
        ("n1", 24.0, 68.0, {"tourism": "wilderness_hut", "name": "Kuutinkämppä", "capacity": "8", "website": "https://example.org"}),
        ("w2", 25.0, 67.5, {"amenity": "shelter", "shelter_type": "lean_to", "name": "Kalliolaavu", "fireplace": "yes"}),
        ("n3", 26.0, 66.0, {"man_made": "tower", "tower:type": "observation", "name": "Torni"}),
    ]
    lip = [lipas(101, 301, "Kalliolaavu", 25.0001, 67.5001, www="https://lipas.example"), lipas(102, 206, "Nuotio", 27.0, 65.0)]
    era = [{"nimi": "Oravankolo", "lat": 68.5, "lon": 23.0, "url": "https://www.eraluvat.fi/x"}]
    fc, _ = kohteet.build(osm, lip, era)
    return fc


def sample_reitit():
    rels = [
        {"id": 9, "tags": {"route": "hiking", "name": "Karhunkierros", "ref": "KK", "network": "nwn", "osmc:symbol": "orange"}, "ways": [1, 2]},
    ]
    ways = {1: [[29.0, 66.3], [29.05, 66.32], [29.1, 66.35]], 2: [[29.1, 66.35], [29.2, 66.4]]}
    return routes.build(rels, ways)


def sample_manifest():
    pk = [{"id": "oulanka", "slug": "oulanka", "name": "Oulangan kansallispuisto", "bbox": [29.0, 66.2, 29.6, 66.5],
           "geometry": {"type": "MultiPolygon", "coordinates": [[[[29.0, 66.2], [29.6, 66.2], [29.6, 66.5], [29.0, 66.2]]]]},
           "label": [29.3, 66.35]}]
    built = {"oulanka": {"bytes": 10, "sha256": SHA, "file": "oulanka-20261206.pmtiles"}}
    m = packages.build_manifest(pk, built, "20261206", "https://erakartat-data.suniapps.com/v1")
    dem = {"oulanka": {"bytes": 5, "sha256": SHA, "file": "oulanka-dem-20261206.pmtiles"}}
    return packages.merge_dem(m, dem, "https://erakartat-data.suniapps.com/v1")


class Sopimukset(unittest.TestCase):
    def assertValid(self, name, data):
        self.assertEqual(tarkista.errors(schema(name), data), [])

    def test_kohteet(self):
        fc = sample_kohteet()
        self.assertEqual(fc["schema"], "suni.erakartat.kohteet/1")
        self.assertGreaterEqual(len(fc["features"]), 4)
        self.assertValid("kohteet", fc)

    def test_reitit(self):
        fc = sample_reitit()
        self.assertEqual(len(fc["features"]), 1)
        self.assertValid("reitit", fc)

    def test_paketit(self):
        m = sample_manifest()
        self.assertEqual(m["packages"][0]["url"], "https://erakartat-data.suniapps.com/v1/packages/oulanka-20261206.pmtiles")
        self.assertIn("dem", m["packages"][0])
        self.assertValid("paketit", m)

    def test_schema_kentta_sama_kuin_koodissa(self):
        for name, const in (("kohteet", kohteet.SCHEMA), ("reitit", routes.SCHEMA), ("paketit", packages.SCHEMA)):
            self.assertEqual(schema(name)["properties"]["schema"]["const"], const, name)

    def test_rikkinainen_hylataan(self):
        fc = sample_kohteet()
        fc["features"][0]["properties"]["laji"] = "hotelli"
        del fc["features"][1]["properties"]["nimi"]
        self.assertEqual(len(tarkista.errors(schema("kohteet"), fc)), 2)
        r = sample_reitit()
        r["features"][0]["geometry"]["type"] = "LineString"
        self.assertTrue(tarkista.errors(schema("reitit"), r))
        m = sample_manifest()
        m["packages"][0]["sha256"] = "xyz"
        m["packages"][0]["dem"]["url"] = "http://h/a.pmtiles"
        self.assertEqual(len(tarkista.errors(schema("paketit"), m)), 2)
        del m["schema"]
        self.assertTrue(tarkista.errors(schema("paketit"), m))

    def test_osm_alue_tunniste(self):
        # osmium --add-unique-id=type_id: polygoniksi muunnettu tie/relaatio saa etuliitteen a (ajo 6.12.2026)
        fc = sample_kohteet()
        fc["features"][0]["properties"]["osm"] = "a91485856"
        self.assertValid("kohteet", fc)

    def test_virheiden_yhteenveto(self):
        fc = sample_kohteet()
        fc["features"] = fc["features"] * 10
        for f in fc["features"]:
            f["properties"]["osm"] = "x1"
        errs = tarkista.errors(schema("kohteet"), fc)
        self.assertEqual(len(errs), tarkista.MAX_ERR + 1)
        self.assertIn("features/*/properties/osm (pattern) x", errs[-1])

    def test_uusi_kentta_ei_riko(self):
        fc = sample_kohteet()
        fc["features"][0]["properties"]["uusi"] = 1
        fc["uusi"] = "x"
        self.assertValid("kohteet", fc)

    def test_vahimmaismaara_ja_komentorivi(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "kohteet.geojson"
            p.write_text(json.dumps(sample_kohteet()), encoding="utf-8")
            self.assertEqual(tarkista.main([str(S / "kohteet.schema.json"), str(p), "--min", "1"]), 0)
            self.assertEqual(tarkista.main([str(S / "kohteet.schema.json"), str(p), "--min", "1000"]), 1)
            p.write_text("{rikki", encoding="utf-8")
            self.assertEqual(tarkista.main([str(S / "kohteet.schema.json"), str(p)]), 1)


if __name__ == "__main__":
    unittest.main()
