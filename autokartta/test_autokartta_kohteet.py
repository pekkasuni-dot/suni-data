import unittest
from datetime import datetime, timezone

import autokartta_kohteet as kohteet

OSM = {
    "elements": [
        {"type": "node", "id": 1, "lat": 60.2, "lon": 24.9, "tags": {"highway": "speed_camera", "direction": "90"}},
        {"type": "node", "id": 2, "lat": 60.2, "lon": 24.9, "tags": {"enforcement": "maxspeed"}},  # sama paikka
        {"type": "node", "id": 3, "lat": 61.0, "lon": 25.0, "tags": {}},
        {"type": "relation", "id": 4, "tags": {"enforcement": "maxspeed"}, "members": [{"type": "node", "ref": 3, "role": "device"}]},
        {"type": "way", "id": 5, "center": {"lat": 62.0, "lon": 26.0}, "tags": {"highway": "rest_area", "name": "Hirvikangas", "toilets": "yes"}},
        {"type": "node", "id": 6, "lat": 62.0003, "lon": 26.0002, "tags": {"highway": "rest_area"}},  # sama alue solmuna
        {"type": "node", "id": 7, "lat": 62.001, "lon": 26.0, "tags": {"amenity": "fuel"}},
        {"type": "node", "id": 8, "lat": 63.0, "lon": 27.0, "tags": {"highway": "services"}},
        {"type": "node", "id": 9, "lat": 63.01, "lon": 27.0, "tags": {"amenity": "restaurant"}},  # 1,1 km: ei kuulu
    ]
}


class Kohteet(unittest.TestCase):
    def setUp(self):
        self.fc = kohteet.build(OSM, datetime(2026, 12, 7, tzinfo=timezone.utc))
        self.p = [f["properties"] for f in self.fc["features"]]

    def test_kamerat(self):
        cams = [p for p in self.p if p["laji"] == "nopeuskamera"]
        self.assertEqual([c["osm"] for c in cams], ["node/1", "relation/4"])
        self.assertEqual(cams[0]["suunta"], 90)
        self.assertNotIn("suunta", cams[1])

    def test_alueet_ja_palvelut(self):
        a = [p for p in self.p if p["laji"] != "nopeuskamera"]
        self.assertEqual(len(a), 2)
        self.assertEqual(a[0], {"laji": "levahdysalue", "osm": "way/5", "nimi": "Hirvikangas", "palvelut": ["wc", "polttoaine"]})
        self.assertEqual(a[1], {"laji": "huoltoalue", "osm": "node/8"})

    def test_kehys(self):
        self.assertEqual(self.fc["schema"], "suni.autokartta.kohteet/1")
        self.assertEqual(self.fc["generated"], "2026-12-07T00:00:00Z")
        self.assertEqual([f["id"] for f in self.fc["features"]], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
