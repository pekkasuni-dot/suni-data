import unittest
from datetime import datetime, timezone

import autokartta_kohteet as kohteet

OSM = {
    "elements": [
        {"type": "node", "id": 1, "lat": 60.2, "lon": 24.9, "tags": {"highway": "speed_camera", "direction": "90"}},
        {"type": "node", "id": 2, "lat": 60.2, "lon": 24.9, "tags": {"enforcement": "maxspeed"}},  # sama paikka
        {"type": "node", "id": 3, "lat": 61.0, "lon": 25.0, "tags": {}},
        {"type": "node", "id": 31, "lat": 60.995, "lon": 25.0, "tags": {}},  # from: etelässä -> ajosuunta pohjoiseen
        {"type": "relation", "id": 4, "tags": {"enforcement": "maxspeed"},
         "members": [{"type": "node", "ref": 3, "role": "device"}, {"type": "node", "ref": 31, "role": "from"}]},
        {"type": "way", "id": 40, "tags": {"highway": "primary", "maxspeed": "80"},
         "geometry": [{"lat": 60.99, "lon": 25.0001}, {"lat": 61.01, "lon": 25.0001}]},
        {"type": "way", "id": 41, "tags": {"highway": "primary", "maxspeed": "FI:urban"},
         "geometry": [{"lat": 60.2, "lon": 24.8}, {"lat": 60.2, "lon": 24.85}]},  # 2,8 km: liian kaukana
        {"type": "way", "id": 5, "center": {"lat": 62.0, "lon": 26.0}, "tags": {"highway": "rest_area", "name": "Hirvikangas", "toilets": "yes"}},
        {"type": "node", "id": 6, "lat": 62.0003, "lon": 26.0002, "tags": {"highway": "rest_area"}},  # sama alue solmuna
        {"type": "node", "id": 7, "lat": 62.001, "lon": 26.0, "tags": {"amenity": "fuel"}},
        {"type": "node", "id": 8, "lat": 63.0, "lon": 27.0, "tags": {"highway": "services"}},
        {"type": "node", "id": 9, "lat": 63.01, "lon": 27.0, "tags": {"amenity": "restaurant"}},  # 1,1 km: ei kuulu
        {"type": "node", "id": 10, "lat": 64.0, "lon": 25.0, "tags": {"amenity": "fuel", "brand": "Neste", "name": "Neste Oulu", "opening_hours": "24/7"}},
        {"type": "way", "id": 11, "center": {"lat": 64.0002, "lon": 25.0002}, "tags": {"amenity": "fuel"}},  # sama asema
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
        self.assertNotIn("rajoitus", cams[0])
        self.assertEqual(cams[1]["rajoitus"], 80)
        self.assertEqual(cams[1]["ajosuunta"], 0)

    def test_rajoitus(self):
        r = kohteet.rajoitus
        self.assertEqual([r("80"), r("60 km/h"), r("FI:urban"), r("none"), r("30 mph"), r(None)], [80, 60, 50, None, None, None])

    def test_alueet_ja_palvelut(self):
        a = [p for p in self.p if p["laji"] in ("levahdysalue", "huoltoalue")]
        self.assertEqual(len(a), 2)
        self.assertEqual(a[0], {"laji": "levahdysalue", "osm": "way/5", "nimi": "Hirvikangas", "palvelut": ["wc", "polttoaine"]})
        self.assertEqual(a[1], {"laji": "huoltoalue", "osm": "node/8"})

    def test_huoltoasemat(self):
        h = [p for p in self.p if p["laji"] == "huoltoasema"]
        # Nimetty asema jää, saman paikan nimetön alue pois; levähdysalueen vieressä oleva asema mukana.
        self.assertEqual(h, [
            {"laji": "huoltoasema", "osm": "node/10", "nimi": "Neste Oulu", "ketju": "Neste", "aukiolo": "24/7"},
            {"laji": "huoltoasema", "osm": "node/7"},
        ])

    def test_kehys(self):
        self.assertEqual(self.fc["schema"], "suni.autokartta.kohteet/1")
        self.assertEqual(self.fc["generated"], "2026-12-07T00:00:00Z")
        self.assertEqual([f["id"] for f in self.fc["features"]], [1, 2, 3, 4, 5, 6])


if __name__ == "__main__":
    unittest.main()
