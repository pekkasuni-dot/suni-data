"""Tarkistaa datatuotteen sopimustaan vasten ennen julkaisua (päätös 126).

Käyttö:
    python3 tools/tarkista.py docs/sopimukset/erakartat/kohteet.schema.json out/kohteet.geojson --min 1000

Tarkistaa:
  1. tiedosto on JSONia ja vastaa JSON Schemaa (draft 2020-12),
  2. (valinnainen) kokoelmassa on vähintään --min kohdetta (features/packages), jotta tyhjä tai
     katkennut haku ei korvaa julkaistua dataa.
Virheessä tulostaa enintään 20 ensimmäistä poikkeamaa (GitHub Actionsin ::error::-muodossa) ja palauttaa 1.
Riippuvuus: jsonschema (pip install jsonschema).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema

MAX_ERR = 20


def load_schema(path: Path) -> dict:
    schema = json.loads(path.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return schema


def errors(schema: dict, data) -> list[str]:
    """Enintään MAX_ERR virhettä + yhteenveto virhetyypeittäin (kenttä ilman indeksejä, sääntö), jos niitä on enemmän."""
    from collections import Counter

    v = jsonschema.Draft202012Validator(schema)
    out, kinds, total = [], Counter(), 0
    for e in sorted(v.iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path]):
        total += 1
        kinds["/".join("*" if isinstance(p, int) else str(p) for p in e.absolute_path) + " (" + str(e.validator) + ")"] += 1
        if len(out) < MAX_ERR:
            where = "/".join(str(p) for p in e.absolute_path) or "(juuri)"
            out.append(f"{where}: {e.message[:300]}")
    if total > len(out):
        out.append(f"yhteensä {total} virhettä: " + "; ".join(f"{k} x{n}" for k, n in kinds.most_common(10)))
    return out


def count(data) -> int:
    if isinstance(data, dict):
        for k in ("features", "packages"):
            if isinstance(data.get(k), list):
                return len(data[k])
    return 0


def check(schema_path: Path, data_path: Path, minimum: int = 0) -> list[str]:
    schema = load_schema(schema_path)
    try:
        data = json.loads(data_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"tiedostoa ei voi lukea JSONina: {e}"]
    errs = errors(schema, data)
    n = count(data)
    if n < minimum:
        errs.append(f"kohteita {n}, vähintään {minimum} vaaditaan")
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("schema", type=Path)
    ap.add_argument("data", type=Path)
    ap.add_argument("--min", type=int, default=0)
    a = ap.parse_args(argv)
    errs = check(a.schema, a.data, a.min)
    name = a.data.name
    if errs:
        for e in errs:
            print(f"::error::{name} ei vastaa sopimusta ({a.schema.name}): {e}")
        return 1
    data = json.loads(a.data.read_text(encoding="utf-8"))
    print(f"{name}: sopimus {data.get('schema', '?')} OK, kohteita {count(data)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
