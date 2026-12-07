"""Tarkistaa Auroran pilvi- ja tuuliennusteet sopimuksia suni.clouds/1 ja suni.wind/1 vasten (päätös 126).

Data tehdään vielä revontulivahti-repossa; tämä tarkistaa julkaistun datan (data.suniapps.com) tai paikallisen kansion.

Käyttö:
    python3 tools/tarkista_aurora.py https://data.suniapps.com/data      # julkaistu data
    python3 tools/tarkista_aurora.py polku/data --ilman-kokoja             # paikallinen kansio, ei isoja kokotiedostoja

Tarkistaa JSON Scheman lisäksi asiat, joita skeema ei näe: hilan rajat ja väli täsmäävät (lat1 = lat0 + (nlat-1)*dlat),
ajat kasvavat ja niitä on stepCount, PNG:n koko = nlon x nlat (8 bit harmaa), tavumäärät (tuuli, 7 vrk) ja että
askeleen t0 kuuluu samaan ajoon kuin meta. Lukee metasta ensimmäisen ja viimeisen askeleen sekä kerrokset ja sumun,
jos meta ilmoittaa ne. Riippuvuus: jsonschema.
"""

from __future__ import annotations

import argparse
import base64
import datetime
import json
import struct
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tarkista  # noqa: E402

S = ROOT / "docs" / "sopimukset" / "aurora"
PILVIMALLIT = ("ecmwf", "icon_eu", "harmonie", "edited")
TUULI = {"ecmwf": ("surface", "850", "500", "300"), "icon_eu": ("surface", "850", "500", "300"),
         "harmonie": ("surface", "850", "500", "300"), "edited": ("surface",)}
RUUDUT_7VRK = ("e7d-0-0.json", "e7d-3-20.json")


def schema(nimi: str, laji: str = "meta") -> dict:
    s = tarkista.load_schema(S / f"{nimi}.schema.json")
    return {"$ref": f"#/$defs/{laji}", "$defs": s["$defs"]}


def run_ms(run) -> int | None:
    if isinstance(run, int):
        return run
    if isinstance(run, str):
        return int(datetime.datetime.fromisoformat(run.replace("Z", "+00:00")).timestamp() * 1000)
    return None


def png_koko(b64: str) -> tuple[int, int, int, int]:
    """(leveys, korkeus, bittisyvyys, väriluokka) PNG:n IHDR-otsakkeesta."""
    raw = base64.b64decode(b64[:64] + "=" * (-len(b64[:64]) % 4))
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise ValueError("ei PNG")
    return struct.unpack(">IIBB", raw[16:26])


def tarkista_hila(g: dict) -> list[str]:
    e = []
    for a, n, d in (("lat", "nlat", "dlat"), ("lon", "nlon", "dlon")):
        ero = g[a + "0"] + (g[n] - 1) * g[d] - g[a + "1"]
        if abs(ero) > max(0.01, 0.01 * g[d]):
            e.append(f"hila: {a}0 + ({n}-1)*{d} = {g[a + '0'] + (g[n] - 1) * g[d]:.4f}, mutta {a}1 = {g[a + '1']}")
    return e


def tarkista_ajat(t: list, n: int | None = None) -> list[str]:
    e = []
    if any(b <= a for a, b in zip(t, t[1:])):
        e.append("times ei ole kasvava")
    if n is not None and len(t) != n:
        e.append(f"times {len(t)} kpl, stepCount {n}")
    return e


def meta_virheet(nimi: str, meta: dict, laji: str = "meta") -> list[str]:
    e = tarkista.errors(schema(nimi, laji), meta)
    if e:
        return e
    return tarkista_hila(meta) + tarkista_ajat(meta["times"], meta.get("stepCount"))


def askel_virheet(nimi: str, laji: str, d: dict, meta: dict) -> list[str]:
    e = tarkista.errors(schema(nimi, laji), d)
    if e:
        return e
    sallitut = {meta["times"][0], run_ms(meta.get("run"))}
    if d["t0"] not in sallitut:
        e.append(f"t0 {d['t0']} ei vastaa metan ajoa (times[0] tai run)")
    if nimi == "pilvet":
        for k in ("vals", "valsLow", "valsMid", "valsHigh", "vis"):
            if k in d:
                w, h, bit, color = png_koko(d[k])
                if (w, h) != (meta["nlon"], meta["nlat"]) or bit != 8 or color != 0:
                    e.append(f"{k}: PNG {w}x{h} {bit} bit väri {color}, odotettu {meta['nlon']}x{meta['nlat']} 8 bit harmaa")
    else:
        n = meta["nlat"] * meta["nlon"]
        for k in ("u", "v"):
            if len(base64.b64decode(d[k])) != n:
                e.append(f"{k}: {len(base64.b64decode(d[k]))} tavua, odotettu nlat*nlon = {n}")
    return e


def koko_virheet(nimi: str, d: dict) -> list[str]:
    e = meta_virheet(nimi, d, "koko")
    if e:
        return e
    n = d["nlat"] * d["nlon"] * len(d["times"])
    if nimi == "pilvet" and len(d["vals"]) != n:
        e.append(f"vals {len(d['vals'])} arvoa, odotettu nlat*nlon*times = {n}")
    if nimi == "tuuli":
        for k in ("u", "v"):
            if len(base64.b64decode(d[k])) != n:
                e.append(f"{k}: väärä tavumäärä, odotettu nlat*nlon*times = {n}")
    return e


def ruutu_virheet(d: dict) -> list[str]:
    e = tarkista.errors(schema("pilvet", "ruutu7vrk"), d)
    if e:
        return e
    e = tarkista_ajat(d["times"])
    n = len(d["times"]) * d["n"] * d["n"]
    for k in ("tcc", "t2m", "ws"):
        b = base64.b64decode(d[k])
        if len(b) != n:
            e.append(f"{k}: {len(b)} tavua, odotettu times*n*n = {n}")
        elif k == "tcc" and max(b) > 100:
            e.append("tcc: arvo yli 100")
    return e


def lue(base: str, nimi: str):
    if base.startswith("http"):
        req = urllib.request.Request(f"{base.rstrip('/')}/{nimi}", headers={"User-Agent": "suni-data-sopimustarkistus"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    return json.loads((Path(base) / nimi).read_text(encoding="utf-8"))


def tarkista_kaikki(base: str, kokotiedostot: bool = True) -> tuple[list[str], int]:
    virheet, n = [], 0

    def kirjaa(tiedosto, errs):
        nonlocal n
        n += 1
        virheet.extend(f"{tiedosto}: {x}" for x in errs)

    def hae(tiedosto):
        try:
            return lue(base, tiedosto)
        except Exception as ex:  # noqa: BLE001 - verkko- ja jäsennysvirheet raportoidaan sopimusvirheinä
            kirjaa(tiedosto, [f"ei voi lukea: {ex}"])
            return None

    jobs = [("pilvet", f"clouds-{m}") for m in PILVIMALLIT] + \
           [("tuuli", f"wind-{m}-{t}") for m, ts in TUULI.items() for t in ts]
    for nimi, pohja in jobs:
        meta = hae(f"{pohja}-meta.json")
        if meta is None:
            continue
        errs = meta_virheet(nimi, meta)
        kirjaa(f"{pohja}-meta.json", errs)
        if errs:
            continue
        viim = meta["stepCount"] - 1
        lajit = [("askel", "")]
        if nimi == "pilvet" and meta.get("layerFiles"):
            lajit.append(("kerrokset", "-layers"))
        if nimi == "pilvet" and meta.get("fogFiles"):
            lajit.append(("sumu", "-fog"))
        for laji, liite in lajit:
            for i in sorted({0, viim} if laji == "askel" else {0}):
                tiedosto = f"{pohja}{liite}-step{i:02d}.json"
                d = hae(tiedosto)
                if d is not None:
                    kirjaa(tiedosto, askel_virheet(nimi, laji, d, meta))
    for tiedosto in RUUDUT_7VRK:
        d = hae(tiedosto)
        if d is not None:
            kirjaa(tiedosto, ruutu_virheet(d))
    if kokotiedostot:
        for nimi, tiedosto in (("pilvet", "clouds-ecmwf.json"), ("tuuli", "wind-ecmwf-surface.json")):
            d = hae(tiedosto)
            if d is not None:
                kirjaa(tiedosto, koko_virheet(nimi, d))
    return virheet, n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="https://data.suniapps.com/data tai paikallinen kansio")
    ap.add_argument("--ilman-kokoja", action="store_true", help="ohita isot kokotiedostot (clouds-ecmwf.json, wind-ecmwf-surface.json)")
    a = ap.parse_args(argv)
    virheet, n = tarkista_kaikki(a.base, not a.ilman_kokoja)
    for v in virheet:
        print(f"::error::{v}")
    print(f"Aurora-sopimukset (suni.clouds/1, suni.wind/1): {n} tiedostoa, {len(virheet)} virhettä")
    return 1 if virheet else 0


if __name__ == "__main__":
    sys.exit(main())
