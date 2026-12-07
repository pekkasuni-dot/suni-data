"""Autokartan sopimustesti (päätös 126): autokartta_kohteet.py:n tuottama data vastaa sopimusta suni.autokartta.kohteet/1.

Ajo repon juuresta: python3 -m unittest discover -s tests -v
"""

import copy
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "autokartta"))
sys.path.insert(0, str(ROOT / "tools"))

import autokartta_kohteet  # noqa: E402
import tarkista  # noqa: E402

SCHEMA = ROOT / "docs" / "sopimukset" / "autokartta" / "kohteet.schema.json"
OSM = {
    "elements": [
        {"type": "node", "id": 1, "lat": 60.2, "lon": 24.9, "tags": {"highway": "speed_camera", "direction": "450"}},
        {"type": "way", "id": 5, "center": {"lat": 62.0, "lon": 26.0}, "tags": {"highway": "services", "name": "ABC", "toilets": "yes"}},
    ]
}


class AutokarttaSopimus(unittest.TestCase):
    def setUp(self):
        self.schema = tarkista.load_schema(SCHEMA)
        self.fc = autokartta_kohteet.build(OSM, datetime(2026, 12, 7, tzinfo=timezone.utc))

    def test_kelpaa(self):
        self.assertEqual(tarkista.errors(self.schema, self.fc), [])
        self.assertEqual(self.fc["features"][0]["properties"]["suunta"], 90)

    def test_schema_kentta(self):
        self.assertEqual(self.schema["properties"]["schema"]["const"], autokartta_kohteet.SCHEMA)

    def test_rikkinainen_hylataan(self):
        fc = copy.deepcopy(self.fc)
        fc["features"][0]["properties"]["laji"] = "kelikamera"
        fc["features"][1]["geometry"]["coordinates"] = [0, 0]
        errs = tarkista.errors(self.schema, fc)
        self.assertTrue(any("laji" in e for e in errs))
        self.assertTrue(any("coordinates" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
