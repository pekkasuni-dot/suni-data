"""Auroran pilvi- ja tuulisopimukset (suni.clouds/1, suni.wind/1, päätös 126).

Metatiedostot ovat oikeaa julkaistua dataa (revontulivahti gh-pages 7.12.2026, tests/fixtures/aurora/; kenttä schema
lisätty, kuten tuottajat kirjoittavat sen 7.12.2026 alkaen); askeleet
tehdään tässä samalla koodauksella kuin revontulivahdin hakuskriptit (scripts/cloud_png.py, fetch-wind-*.py,
fetch-ecmwf-7d.py), jotta testi ei kasvata repoa. Julkaistu data tarkistetaan työnkululla aurora-sopimus.yml.

Ajo repon juuresta: python3 -m unittest discover -s tests -v
"""

import base64
import copy
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import tarkista_aurora as T  # noqa: E402

F = ROOT / "tests" / "fixtures" / "aurora"


def meta(nimi):
    return json.loads((F / f"{nimi}-meta.json").read_text(encoding="utf-8"))


def png(w, h, arvo=50, bit=8, color=0):
    """Harmaasävy-PNG base64:nä (sama muoto kuin cloud_png.encode)."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes([arvo]) * w for _ in range(h))
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, bit, color, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    return base64.b64encode(data).decode("ascii")


def tavut(n, arvo=128):
    return base64.b64encode(bytes([arvo]) * n).decode("ascii")


def pilviaskel(m, t0=None, **extra):
    d = {"t0": m["times"][0] if t0 is None else t0, "vals": png(m["nlon"], m["nlat"])}
    d.update(extra)
    return d


def ruutu(n=11, ajat=5):
    t = [1796601600000 + i * 10800000 for i in range(ajat)]
    return {"schema": "suni.clouds/1", "run": t[0], "generated": t[0] + 1, "source": "ecmwf", "lat0": 55.0, "lon0": -30.0, "d": 0.25, "n": n,
            "times": t, "t2mOff": 60.0, "t2mScale": 2.0, "wsScale": 4.0,
            "tcc": tavut(ajat * n * n, 40), "t2m": tavut(ajat * n * n), "ws": tavut(ajat * n * n, 20)}


class AuroraSopimukset(unittest.TestCase):
    def test_oikeat_metat_kelpaavat(self):
        for f in sorted(F.glob("*-meta.json")):
            nimi = "pilvet" if f.name.startswith("clouds-") else "tuuli"
            with self.subTest(f.name):
                self.assertEqual(T.meta_virheet(nimi, json.loads(f.read_text(encoding="utf-8"))), [])

    def test_kaikki_mallit_ja_tasot_mukana(self):
        nimet = {f.name[:-10] for f in F.glob("*-meta.json")}
        odotetut = {f"clouds-{m}" for m in T.PILVIMALLIT} | {f"wind-{m}-{t}" for m, ts in T.TUULI.items() for t in ts}
        self.assertEqual(nimet, odotetut)

    def test_pilviaskeleet(self):
        for malli in T.PILVIMALLIT:
            m = meta(f"clouds-{malli}")
            with self.subTest(malli):
                self.assertEqual(T.askel_virheet("pilvet", "askel", pilviaskel(m), m), [])
                w, h = m["nlon"], m["nlat"]
                lay = {"t0": m["times"][0], "valsLow": png(w, h), "valsMid": png(w, h), "valsHigh": png(w, h)}
                self.assertEqual(T.askel_virheet("pilvet", "kerrokset", lay, m), [])
                self.assertEqual(T.askel_virheet("pilvet", "sumu", {"t0": m["times"][0], "vis": png(w, h, 100)}, m), [])

    def test_ajon_tunniste(self):
        # HARMONIE: t0 = ajo (t0Kind 'run'), ISO-muotoinen run metassa; editoitu: t0 = run ms
        m = meta("clouds-harmonie")
        self.assertEqual(T.askel_virheet("pilvet", "askel", pilviaskel(m, T.run_ms(m["run"]), t0Kind="run"), m), [])
        e = meta("clouds-edited")
        self.assertEqual(T.askel_virheet("pilvet", "askel", pilviaskel(e, e["run"]), e), [])
        self.assertTrue(T.askel_virheet("pilvet", "askel", pilviaskel(m, 1700000000000), m))   # eri ajo

    def test_tuuliaskeleet(self):
        for malli, tasot in T.TUULI.items():
            for taso in tasot:
                m = meta(f"wind-{malli}-{taso}")
                n = m["nlat"] * m["nlon"]
                with self.subTest(f"{malli}-{taso}"):
                    self.assertEqual(T.askel_virheet("tuuli", "askel", {"t0": m["times"][0], "u": tavut(n), "v": tavut(n)}, m), [])
                    self.assertTrue(T.askel_virheet("tuuli", "askel", {"t0": m["times"][0], "u": tavut(n - 1), "v": tavut(n)}, m))

    def test_kokotiedostot(self):
        m = meta("clouds-ecmwf")
        k = {x: m[x] for x in ("schema", "generated", "source", "lat0", "lat1", "lon0", "lon1", "nlat", "nlon", "dlat", "dlon", "times")}
        k["vals"] = [7] * (m["nlat"] * m["nlon"] * len(m["times"]))
        self.assertEqual(T.koko_virheet("pilvet", k), [])
        k["vals"] = k["vals"][:-1]
        self.assertTrue(T.koko_virheet("pilvet", k))
        w = meta("wind-ecmwf-surface")
        n = w["nlat"] * w["nlon"] * len(w["times"])
        wk = {x: v for x, v in w.items() if x != "stepCount"}
        wk.update(u=tavut(n), v=tavut(n))
        self.assertEqual(T.koko_virheet("tuuli", wk), [])

    def test_7vrk_ruutu(self):
        self.assertEqual(T.ruutu_virheet(ruutu()), [])
        r = ruutu()
        r["tcc"] = tavut(5 * 11 * 11, 101)
        self.assertEqual(T.ruutu_virheet(r), ["tcc: arvo yli 100"])
        r = ruutu()
        r["ws"] = tavut(10)
        self.assertTrue(T.ruutu_virheet(r))

    def test_rikkinainen_hylataan(self):
        m = meta("clouds-icon_eu")
        self.assertTrue(T.askel_virheet("pilvet", "askel", {"t0": m["times"][0], "vals": png(10, 10)}, m))       # väärä koko
        self.assertTrue(T.askel_virheet("pilvet", "askel", {"t0": m["times"][0], "vals": png(m["nlon"], m["nlat"], color=2)}, m))
        self.assertTrue(T.askel_virheet("pilvet", "askel", {"t0": m["times"][0], "vals": [1, 2]}, m))
        rikki = copy.deepcopy(m)
        rikki["lat1"] += 1                      # hilan rajat eivät täsmää välin kanssa
        self.assertTrue(T.meta_virheet("pilvet", rikki))
        rikki = copy.deepcopy(m)
        rikki["stepCount"] += 1                 # ajat ja askelmäärä eri
        self.assertTrue(T.meta_virheet("pilvet", rikki))
        rikki = copy.deepcopy(m)
        del rikki["layerFiles"]
        self.assertTrue(T.meta_virheet("pilvet", rikki))
        rikki = copy.deepcopy(m)
        rikki["schema"] = "suni.clouds/2"       # väärä sopimus
        self.assertTrue(T.meta_virheet("pilvet", rikki))
        del rikki["schema"]                     # puuttuva sopimustunnus
        self.assertTrue(T.meta_virheet("pilvet", rikki))
        r = ruutu()
        del r["schema"]
        self.assertTrue(T.ruutu_virheet(r))
        w = meta("wind-harmonie-850")
        del w["vmin"]
        self.assertTrue(T.meta_virheet("tuuli", w))

    def test_uusi_kentta_ei_riko_schema_pakollinen(self):
        m = meta("clouds-harmonie")
        m["uusi"] = 1
        self.assertEqual(T.meta_virheet("pilvet", m), [])
        w = meta("wind-icon_eu-surface")
        del w["schema"]
        self.assertTrue(T.meta_virheet("tuuli", w))

    def test_koko_ajo_kansiosta(self):
        with tempfile.TemporaryDirectory() as d:
            for f in F.glob("*-meta.json"):
                m = json.loads(f.read_text(encoding="utf-8"))
                pohja = f.name[:-10]
                (Path(d) / f.name).write_text(json.dumps(m), encoding="utf-8")
                t0 = T.run_ms(m["run"]) if m.get("run") is not None else m["times"][0]
                askeleet = {0, m["stepCount"] - 1}
                for i in askeleet:
                    if pohja.startswith("clouds-"):
                        d0 = pilviaskel(m, t0)
                        w, h = m["nlon"], m["nlat"]
                        (Path(d) / f"{pohja}-step{i:02d}.json").write_text(json.dumps(d0), encoding="utf-8")
                        if i == 0 and m.get("layerFiles"):
                            lay = {"t0": t0, "valsLow": png(w, h), "valsMid": png(w, h), "valsHigh": png(w, h)}
                            (Path(d) / f"{pohja}-layers-step00.json").write_text(json.dumps(lay), encoding="utf-8")
                        if i == 0 and m.get("fogFiles"):
                            (Path(d) / f"{pohja}-fog-step00.json").write_text(json.dumps({"t0": t0, "vis": png(w, h)}), encoding="utf-8")
                    else:
                        n = m["nlat"] * m["nlon"]
                        (Path(d) / f"{pohja}-step{i:02d}.json").write_text(json.dumps({"t0": t0, "u": tavut(n), "v": tavut(n)}), encoding="utf-8")
            for r in T.RUUDUT_7VRK:
                (Path(d) / r).write_text(json.dumps(ruutu()), encoding="utf-8")
            self.assertEqual(T.main([d, "--ilman-kokoja"]), 0)
            (Path(d) / "clouds-harmonie-step00.json").unlink()
            self.assertEqual(T.main([d, "--ilman-kokoja"]), 1)


if __name__ == "__main__":
    unittest.main()
