import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import linkcheck
from linkcheck import classify, normalize


class Luokittelu(unittest.TestCase):
    def test_perus(self):
        self.assertEqual(classify(200, "https://a.fi/x", "https://a.fi/x"), "ok")
        self.assertEqual(classify(404, "https://a.fi/x", "https://a.fi/x"), "dead")
        self.assertEqual(classify(410, "https://a.fi/x", "https://a.fi/x"), "dead")

    def test_epavarma_sailyy(self):
        for s in (403, 429, 500, 503, None):
            self.assertEqual(classify(s, "https://a.fi/x", "https://a.fi/x"), "unknown")

    def test_ohjaus_etusivulle_on_kuollut(self):
        self.assertEqual(classify(200, "https://a.fi/vanha/sivu", "https://a.fi/"), "dead")
        # alun perin etusivu: ok
        self.assertEqual(classify(200, "https://a.fi/", "https://a.fi/"), "ok")
        # ohjaus toiseen syväpolkuun: ok
        self.assertEqual(classify(200, "https://a.fi/vanha", "https://a.fi/fi/kohteet/uusi"), "ok")

    def test_pehmea_404(self):
        self.assertEqual(classify(200, "https://l.fi/x", "https://l.fi/x", "<h1>Metsään meni.</h1>"), "dead")


class Siistinta(unittest.TestCase):
    def test_skeema_lisataan(self):
        self.assertEqual(normalize("forssa.fi"), "https://forssa.fi")
        self.assertEqual(normalize("www.luontoon.fi/pallas"), "https://www.luontoon.fi/pallas")
        self.assertEqual(normalize("http://a.fi/x"), "http://a.fi/x")

    def test_useita_osoitteita_ensimmainen(self):
        self.assertEqual(normalize("http://www.rauma.fi/tuottajat/vesiluoma           http://www.selkameri.fi/kohteet/show/81"), "http://www.rauma.fi/tuottajat/vesiluoma")
        self.assertEqual(normalize("https://e.fi/k/?id=1, https://e.fi/k/?id=2"), "https://e.fi/k/?id=1")

    def test_ei_osoite(self):
        self.assertIsNone(normalize("Petäys-paloisten kyläyhdistys"))
        self.assertIsNone(normalize(""))
        self.assertIsNone(normalize("ftp://a.fi/x"))
        self.assertIsNone(normalize("javascript:alert(1)"))

    def test_aakkoset_koodataan(self):
        self.assertEqual(normalize("www.itäranta.fi"), "https://www.xn--itranta-6wa.fi")
        self.assertEqual(normalize("https://t.com/tahkon-kyläyhdistys/kodat"), "https://t.com/tahkon-kyl%C3%A4yhdistys/kodat")
        self.assertTrue(normalize("https://t.com/x y".replace(" ", "")) .isascii())


class Palvelin(unittest.TestCase):
    """Oikea HTTP-palvelin: 200, 404, ohjaus syväpolulle ja etusivulle, pehmeä 404."""

    @classmethod
    def setUpClass(cls):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                p = self.path
                if p == "/ok":
                    self._send(200, "<html>ok</html>")
                elif p == "/vanha":
                    self.send_response(301)
                    self.send_header("Location", "/uusi")
                    self.end_headers()
                elif p == "/uusi":
                    self._send(200, "<html>uusi</html>")
                elif p == "/etusivulle":
                    self.send_response(302)
                    self.send_header("Location", "/")
                    self.end_headers()
                elif p == "/":
                    self._send(200, "<html>etusivu</html>")
                elif p == "/pehmea":
                    self._send(200, "<html><h1>Metsään meni.</h1></html>")
                else:
                    self._send(404, "ei")

            def _send(self, code, body):
                b = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

        cls.srv = HTTPServer(("127.0.0.1", 0), H)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_run(self):
        b = self.base
        feats = [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [25, 68]}, "properties": {"laji": "laavu", "www": u}}
            for u in (b + "/ok", b + "/vanha", b + "/etusivulle", b + "/pehmea", b + "/puuttuu")
        ]
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [25, 68]}, "properties": {"laji": "laavu"}})
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [25, 68]}, "properties": {"laji": "laavu", "www": "Jokin yhdistys"}})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "k.geojson"
            p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
            stat = linkcheck.run(p, workers=4)
            out = json.loads(p.read_text())["features"]
        www = [f["properties"].get("www") for f in out]
        self.assertEqual(www[0], b + "/ok")
        self.assertEqual(www[1], b + "/uusi")  # ohjaus seurattu, uusi osoite talteen
        self.assertEqual(www[2:5], [None, None, None])
        self.assertEqual(www[5], None)
        self.assertEqual(www[6], None)  # ei osoite: poistetaan, ei kaadu
        self.assertEqual(stat["osoitteita"], 5)
        self.assertEqual(stat["siistitty"], 1)
        self.assertEqual(stat["ok"], 2)
        self.assertEqual(stat["kuollut"], 3)
        self.assertEqual(stat["poistettu_kohteilta"], 3)


if __name__ == "__main__":
    unittest.main()
