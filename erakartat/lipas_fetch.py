"""Hakee Lipaksesta tuvat (302), laavut/kodat (301), tulipaikat (206) ja luontotornit (204).

Käyttö: python pipeline/lipas_fetch.py out/lipas
Tallentaa tyypeittäin tN.jsonl-tiedostot (yksi kohde per rivi).
Lipas API V2, CC BY 4.0. Ei avainta.
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://api.lipas.fi/v2/sports-sites"
TYPES = (302, 301, 206, 204)  # 204 = luontotorni (lintu- ja näkötornit, 5.11.2026)


def get(url: str, tries: int = 3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "karttasovellus-pipeline/0.1"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(5 * (n + 1))


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for t in TYPES:
        page, n = 1, 0
        with open(out / f"t{t}.jsonl", "w", encoding="utf-8") as f:
            while True:
                d = get(f"{API}?type-codes={t}&page-size=100&page={page}")
                for item in d["items"]:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
                    n += 1
                if page >= d["pagination"]["total-pages"]:
                    break
                page += 1
        print(f"Lipas {t}: {n}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
