import json
import tempfile
import unittest
from pathlib import Path

from era_vanhat import extract, main


def feat(lon, lat, **p):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": p}


class EraVanhat(unittest.TestCase):
    def test_poiminta(self):
        fc = {"features": [
            feat(28.1, 68.2, laji="varaustupa", nimi="Muhikon varaustupa", era="https://www.eraluvat.fi/x/1"),
            feat(28.2, 68.3, laji="laavu", nimi="Laavu"),
            feat(28.1, 68.2, laji="varaustupa", nimi="Tupla", era="https://www.eraluvat.fi/x/1"),
        ]}
        self.assertEqual(extract(fc), [{"nimi": "Muhikon varaustupa", "lat": 68.2, "lon": 28.1, "url": "https://www.eraluvat.fi/x/1"}])

    def test_ei_linkkeja_pysayttaa(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "k.geojson", Path(d) / "era.json"
            src.write_text(json.dumps({"features": [feat(1, 2, laji="laavu")]}))
            self.assertEqual(main(src, dst), 1)
            self.assertFalse(dst.exists())
            self.assertEqual(main(Path(d) / "puuttuu.geojson", dst), 1)
            src.write_text(json.dumps({"features": [feat(1, 2, laji="varaustupa", era="https://www.eraluvat.fi/y")]}))
            self.assertEqual(main(src, dst), 0)
            self.assertEqual(len(json.loads(dst.read_text())), 1)


if __name__ == "__main__":
    unittest.main()
