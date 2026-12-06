import unittest

from kohteet import build, classify_lipas, classify_osm, dist_m


def osm(oid, lon, lat, **tags):
    return (oid, lon, lat, tags)


def lipas(lid, code, name, lon, lat, **extra):
    s = {
        "lipas-id": lid,
        "name": name,
        "type": {"type-code": code},
        "status": "active",
        "location": {"geometries": {"features": [{"geometry": {"type": "Point", "coordinates": [lon, lat]}}]}},
    }
    s.update(extra)
    return (s, lon, lat)


class Luokittelu(unittest.TestCase):
    def test_tuvat(self):
        self.assertEqual(classify_osm({"tourism": "wilderness_hut", "name": "Kuutinkämppä"}), "autiotupa")
        self.assertEqual(
            classify_osm({"tourism": "wilderness_hut", "name": "Oravankolo", "reservation": "required"}), "varaustupa"
        )
        self.assertEqual(classify_osm({"tourism": "wilderness_hut", "name": "Muhikon varaustupa"}), "varaustupa")
        self.assertEqual(classify_osm({"tourism": "wilderness_hut", "name": "Saanajärven päivätupa"}), "paivatupa")

    def test_suojat(self):
        self.assertEqual(classify_osm({"amenity": "shelter", "shelter_type": "lean_to"}), "laavu")
        self.assertEqual(classify_osm({"amenity": "shelter", "shelter_type": "basic_hut", "name": "Laavukota"}), "kota")
        self.assertEqual(classify_osm({"amenity": "shelter", "shelter_type": "picnic_shelter"}), "katos")
        # Bussikatokset ja nimettömät tyypittömät suojat jäävät pois.
        self.assertIsNone(classify_osm({"amenity": "shelter", "shelter_type": "public_transport"}))
        self.assertIsNone(classify_osm({"amenity": "shelter"}))
        self.assertEqual(classify_osm({"amenity": "shelter", "name": "Kalliolaavu"}), "laavu")

    def test_tornit(self):
        # Lintutorni: kaikki bird_hide-kohteet (alatagia ei käytetä Suomessa), myös hide/shelter-alatyypit.
        self.assertEqual(classify_osm({"leisure": "bird_hide"}), "lintutorni")
        self.assertEqual(classify_osm({"leisure": "bird_hide", "bird_hide": "hide", "name": "Piilokoju"}), "lintutorni")
        self.assertEqual(classify_osm({"leisure": "bird_hide", "bird_hide": "tower"}), "lintutorni")
        # Molemmat tagit: lintutorni voittaa.
        self.assertEqual(classify_osm({"leisure": "bird_hide", "man_made": "tower", "tower:type": "observation"}), "lintutorni")
        # Lintutorni, joka on merkitty vain näkötorniksi tai näköalapaikaksi: nimi ratkaisee.
        self.assertEqual(classify_osm({"man_made": "tower", "tower:type": "observation", "name": "Porvarinlahden lintutorni"}), "lintutorni")
        self.assertEqual(classify_osm({"tourism": "viewpoint", "name": "Kurjenjärven lintutorni"}), "lintutorni")
        # Näkötorni.
        self.assertEqual(classify_osm({"man_made": "tower", "tower:type": "observation", "name": "Jaalan näkötorni"}), "nakotorni")
        self.assertEqual(classify_osm({"man_made": "tower", "tower:type": "observation"}), "nakotorni")
        self.assertEqual(classify_osm({"tourism": "viewpoint", "name": "Aulangon näkötorni"}), "nakotorni")
        # Pois: hirvitorni, muut tornit, pelkkä näköalapaikka ja -tasanne, nimetön torni.
        self.assertIsNone(classify_osm({"amenity": "hunting_stand"}))
        self.assertIsNone(classify_osm({"amenity": "hunting_stand", "name": "Hirvitorni"}))
        self.assertIsNone(classify_osm({"man_made": "tower", "tower:type": "communication"}))
        self.assertIsNone(classify_osm({"man_made": "water_tower", "name": "Vesitorni"}))
        self.assertIsNone(classify_osm({"man_made": "mast", "tower:type": "observation"}))
        self.assertIsNone(classify_osm({"tourism": "viewpoint", "name": "Hepoköngäs näköalatasanne"}))
        self.assertIsNone(classify_osm({"man_made": "tower"}))
        # Vanhat lajit eivät muutu: lintutornin laavu pysyy laavuna.
        self.assertEqual(classify_osm({"amenity": "shelter", "shelter_type": "lean_to", "leisure": "bird_hide"}), "laavu")
        # Lipas 204 luontotorni.
        self.assertEqual(classify_lipas(lipas(1, 204, "Niittyjärven lintutorni", 25, 62)[0]), "lintutorni")
        self.assertEqual(classify_lipas(lipas(2, 204, "Hopianulkin näkötorni", 25, 62)[0]), "nakotorni")
        self.assertEqual(classify_lipas(lipas(3, 204, "Isonevan luontotorni", 25, 62)[0]), "nakotorni")

    def test_tornit_yhdistyvat(self):
        fc, st = build(
            [osm("n1", 25.0, 62.0, man_made="tower", **{"tower:type": "observation"}, name="Särkilammin lintutorni")],
            [lipas(9, 204, "Särkilammin lintutorni", 25.0005, 62.0), lipas(10, 204, "Uusi näkötorni", 26.0, 62.0)],
        )
        p = {f["properties"]["nimi"]: f["properties"] for f in fc["features"]}
        self.assertEqual(p["Särkilammin lintutorni"]["src"], "osm+lipas")
        self.assertEqual(p["Särkilammin lintutorni"]["laji"], "lintutorni")
        self.assertEqual(p["Uusi näkötorni"]["laji"], "nakotorni")
        self.assertEqual(st["yhteensa"], 2)

    def test_lintutorni_lipaksen_nimesta(self):
        # Puhelintesti 5.11.: OSM:ssä nimetön näkötorni, Lipaksessa "Veteraanimajan lintutorni" -> lintutorni.
        fc, st = build(
            [osm("n1", 24.12192, 64.44178, man_made="tower", **{"tower:type": "observation"})],
            [lipas(5, 204, "Veteraanimajan lintutorni", 24.1221, 64.4418)],
        )
        p = fc["features"][0]["properties"]
        self.assertEqual((p["laji"], p["nimi"], p["src"]), ("lintutorni", "Veteraanimajan lintutorni", "osm+lipas"))
        self.assertEqual(st["kasittely"]["torni_lintutorniksi_lipaksesta"], 1)
        # Näkötorni ei muutu, jos Lipaksenkaan nimi ei viittaa lintuihin.
        fc, _ = build(
            [osm("n2", 25.0, 62.0, man_made="tower", **{"tower:type": "observation"}, name="Jaalan näkötorni")],
            [lipas(6, 204, "Jaalan näkötorni", 25.0001, 62.0)],
        )
        self.assertEqual(fc["features"][0]["properties"]["laji"], "nakotorni")

    def test_tulipaikka_ja_muut(self):
        self.assertEqual(classify_osm({"leisure": "firepit"}), "tulipaikka")
        self.assertIsNone(classify_osm({"amenity": "bench"}))

    def test_lipas(self):
        self.assertEqual(classify_lipas({"type": {"type-code": 302}, "name": "Autiotupa Siilastupa"}), "autiotupa")
        self.assertEqual(classify_lipas({"type": {"type-code": 302}, "name": "Villenkämppä päivätupa"}), "paivatupa")
        self.assertEqual(classify_lipas({"type": {"type-code": 301}, "name": "Kantojärven kota"}), "kota")
        self.assertEqual(classify_lipas({"type": {"type-code": 206}, "name": "Nuotiopaikka"}), "tulipaikka")
        self.assertIsNone(classify_lipas({"type": {"type-code": 1110}, "name": "Puisto"}))


class Yhdistaminen(unittest.TestCase):
    def test_lahekkaiset_yhdistetaan(self):
        o = [osm("n1", 25.0, 68.0, tourism="wilderness_hut", name="Siilastupa")]
        l = [lipas(7, 302, "Autiotupa Siilastupa", 25.0015, 68.0005, www="https://luontoon.fi/x")]
        fc, st = build(iter(o), iter(l))
        self.assertEqual(len(fc["features"]), 1)
        p = fc["features"][0]["properties"]
        self.assertEqual(p["src"], "osm+lipas")
        self.assertEqual(p["lipas"], 7)
        self.assertEqual(p["www"], "https://luontoon.fi/x")
        self.assertEqual(st["kasittely"]["yhdistetty"], 1)

    def test_kaukaiset_ja_eri_lajit_erillaan(self):
        o = [
            osm("n1", 25.0, 68.0, amenity="shelter", shelter_type="lean_to"),
            osm("n2", 26.0, 68.0, leisure="firepit"),
        ]
        l = [
            lipas(1, 301, "Laavu", 25.01, 68.0),  # ~420 m: liian kaukana
            lipas(2, 302, "Tupa", 26.0001, 68.0),  # tupa ei yhdisty tulipaikkaan
        ]
        fc, _ = build(iter(o), iter(l))
        self.assertEqual(len(fc["features"]), 4)

    def test_yksi_osm_kohde_vain_yhdelle_lipakselle(self):
        o = [osm("n1", 25.0, 68.0, amenity="shelter", shelter_type="lean_to")]
        l = [lipas(1, 301, "A laavu", 25.0001, 68.0), lipas(2, 301, "B laavu", 25.0002, 68.0)]
        fc, _ = build(iter(o), iter(l))
        self.assertEqual(len(fc["features"]), 2)

    def test_sama_nimi_sallii_pidemman_etaisyyden(self):
        o = [osm("n1", 25.0, 68.0, tourism="wilderness_hut", name="Kuutinkämppä")]
        l = [lipas(1, 302, "Kuutinkämppä", 25.0, 68.004)]  # ~445 m
        fc, _ = build(iter(o), iter(l))
        self.assertEqual(len(fc["features"]), 1)

    def test_etaisyys(self):
        self.assertAlmostEqual(dist_m(25.0, 68.0, 25.0, 68.001), 111.2, delta=0.5)


class Eraluvat(unittest.TestCase):
    def test_liitetaan_lahimpaan_tupaan_ja_lisataan_uusi(self):
        era = [
            {"nimi": "Pikku-Hossa", "lon": 29.1346, "lat": 65.4683, "url": "https://www.eraluvat.fi/kohteet/pikku-hossa-1092"},
            {"nimi": "Kaukotupa", "lon": 25.0, "lat": 66.0, "url": "https://www.eraluvat.fi/kohteet/kaukotupa-1"},
        ]
        fc, st = build(
            [osm("node/1", 29.1350, 65.4684, tourism="wilderness_hut", name="Pikku-Hossa")], [], era
        )
        props = [f["properties"] for f in fc["features"]]
        self.assertEqual(len(props), 2)
        a = next(p for p in props if p["nimi"] == "Pikku-Hossa")
        self.assertEqual(a["laji"], "varaustupa")
        self.assertTrue(a["era"].endswith("1092"))
        b = next(p for p in props if p["nimi"] == "Kaukotupa")
        self.assertEqual(b["src"], "era")
        self.assertEqual(st["kasittely"]["era_yhdistetty"], 1)
        self.assertEqual(st["kasittely"]["era_uusi"], 1)


if __name__ == "__main__":
    unittest.main()
