import unittest

from routes import build, line_km

# ~11 km pitkä viiva (0.1 astetta leveyttä)
LONG = [[25.0, 65.0], [25.0, 65.05], [25.0, 65.1]]


class T(unittest.TestCase):
    def rel(self, **tags):
        return {"id": 1, "tags": {"route": "hiking", **tags}, "ways": [10, 11]}

    def test_pituus(self):
        self.assertAlmostEqual(line_km(LONG), 11.1, delta=0.2)

    def test_perus(self):
        fc = build([self.rel(name="Karhunkierros", network="nwn", ref="1")], {10: LONG, 11: [[25.0, 65.1], [25.0, 65.12]]})
        f = fc["features"][0]
        self.assertEqual(f["properties"]["nimi"], "Karhunkierros")
        self.assertEqual(f["properties"]["verkko"], "nwn")
        self.assertEqual(len(f["geometry"]["coordinates"]), 2)
        self.assertGreater(f["properties"]["pituus"], 12)

    def test_suodatus(self):
        ways = {10: LONG}
        self.assertEqual(build([self.rel()], ways)["features"], [])  # ei nimeä
        self.assertEqual(build([self.rel(name="X", access="private")], ways)["features"], [])
        self.assertEqual(build([self.rel(name="X")], {10: [[25, 65], [25, 65.005]]})["features"], [])  # liian lyhyt
        self.assertEqual(build([{"id": 2, "tags": {"route": "bicycle", "name": "Y"}, "ways": [10]}], ways)["features"], [])

    def test_tunnus_ilman_nimea(self):
        f = build([self.rel(ref="A12")], {10: LONG})["features"][0]
        self.assertEqual(f["properties"]["nimi"], "Reitti A12")

    def test_distance_tagi_vain_jos_uskottava(self):
        f = build([self.rel(name="X", distance="50")], {10: LONG})["features"][0]
        self.assertLess(f["properties"]["pituus"], 15)  # 50 km ei täsmää geometriaan
        f = build([self.rel(name="X", distance="10,5 km")], {10: LONG})["features"][0]
        self.assertEqual(f["properties"]["pituus"], 10.5)


    def test_mutkat_sailyvat(self):
        # Polku, jossa ~4 m:n poikkeama suorasta (0.00009 astetta pituutta 65° leveydellä): 2 m:n yksinkertaistus säilyttää mutkan,
        # alle 1 m:n poikkeama oikaistaan.
        mutka = [[25.0, 65.0], [25.00009, 65.05], [25.0, 65.1]]
        f = build([self.rel(name="X")], {10: mutka})["features"][0]
        self.assertEqual(len(f["geometry"]["coordinates"][0]), 3)
        suora = [[25.0, 65.0], [25.00001, 65.05], [25.0, 65.1]]
        f = build([self.rel(name="X")], {10: suora})["features"][0]
        self.assertEqual(len(f["geometry"]["coordinates"][0]), 2)

if __name__ == "__main__":
    unittest.main()
