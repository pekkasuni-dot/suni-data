"""Tarkistaa kohteiden www-osoitteet ja poistaa kuolleet.

Käyttö: python pipeline/linkcheck.py out/kohteet.geojson [--workers 16]

OSM:n ja Lipaksen osoitteet vanhenevat (esim. luontoon.fi:n vanhat sivupolut antavat
"Metsään meni" -sivun). Jokainen yksilöllinen osoite haetaan kerran:
- toimiva osoite säilyy (ohjauksen jälkeinen osoite korvaa vanhan);
- kuollut osoite (404/410, DNS ei toimi, ohjaus etusivulle tai luontoon.fi:n virhesivu) poistetaan kohteelta;
- epävarma tulos (aikakatkaisu, 403, 5xx) säilytetään epäilyksen hyödyksi.
Vain standardikirjasto.
"""

from __future__ import annotations

import argparse
import json
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

UA = "Mozilla/5.0 (compatible; karttasovellus-linkcheck/0.1; +https://github.com/pekkasuni-dot/Karttasovellus)"
SOFT_404_MARKERS = ("Metsään meni",)  # luontoon.fi:n virhesivu


def normalize(raw: str) -> str | None:
    """Siistii OSM/Lipas-kentän osoitteeksi tai palauttaa None, jos kentässä ei ole osoitetta.

    Kentissä on mm. osoitteita ilman http(s)://-alkua, useita osoitteita peräkkäin (väli, pilkku,
    puolipiste), ääkkösiä sekä pelkkää tekstiä (esim. yhdistyksen nimi). Tulos on ASCII-muotoinen
    (IDNA-verkkotunnus, prosenttikoodattu polku).
    """
    first = re.split(r"[\s,;]+", (raw or "").strip())[0]
    if not first:
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", first, re.I):
        if not re.match(r"^[^\W_][\w-]*(\.[^\W_][\w-]*)+(:\d+)?([/?#]|$)", first):
            return None  # ei verkkotunnuksen näköinen (esim. pelkkä nimi)
        first = "https://" + first
    try:
        sp = urlsplit(first)
        if sp.scheme.lower() not in ("http", "https") or not sp.hostname:
            return None
        host = sp.hostname.encode("idna").decode("ascii")
        netloc = host + (f":{sp.port}" if sp.port else "")
        path = quote(sp.path, safe="/%:@!$&'()*+,;=-._~")
        query = quote(sp.query, safe="=&%+/?:@,;!$'()*-._~")
        return urlunsplit((sp.scheme.lower(), netloc, path, query, ""))
    except (ValueError, UnicodeError):
        return None


def classify(status: int | None, orig: str, final: str, body: str = "") -> str:
    """'ok' | 'dead' | 'unknown'. status None = verkkovirhe, joka luokitellaan kutsujan puolella."""
    if status is None:
        return "unknown"
    if status in (404, 410):
        return "dead"
    if status >= 400:
        return "unknown"  # 403 (botit estetty), 429, 5xx: ei voida päätellä
    o, f = urlsplit(orig), urlsplit(final)
    # Syväpolku ohjattu etusivulle = sivu on poistettu
    if o.path.strip("/") and not f.path.strip("/") and not f.query:
        return "dead"
    if any(m in body for m in SOFT_404_MARKERS):
        return "dead"
    return "ok"


def fetch(url: str, timeout: float = 15.0) -> tuple[int | None, str, str, str]:
    """Palauttaa (status, lopullinen osoite, runko-osa, virhe)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.5"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(60000).decode("utf-8", "replace") if "html" in (r.headers.get("Content-Type") or "") else ""
            return r.status, r.geturl(), body, ""
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read(60000).decode("utf-8", "replace")
        except Exception:
            pass
        return e.code, url, body, ""
    except urllib.error.URLError as e:
        reason = e.reason
        # Nimeä ei löydy = kuollut verkkotunnus
        if isinstance(reason, socket.gaierror):
            return 404, url, "", "dns"
        if isinstance(reason, (socket.timeout, TimeoutError, ssl.SSLError, ConnectionError)):
            return None, url, "", str(reason)
        return None, url, "", str(reason)
    except Exception as e:  # noqa: BLE001
        return None, url, "", str(e)


def check(url: str) -> tuple[str, str, str]:
    """(tulos, osoite jota käytetään, syy)."""
    status, final, body, err = fetch(url)
    if err == "dns":
        return "dead", url, "dns"
    res = classify(status, url, final, body)
    if res == "ok":
        return res, final, "ok"
    if status is None:
        why = "virhe: " + err[:40]
    elif res == "dead" and status < 400:
        why = "etusivulle" if not urlsplit(final).path.strip("/") else "pehmea404"
    else:
        why = f"HTTP {status}"
    return res, url, why


def run(path: Path, workers: int = 16) -> dict:
    fc = json.loads(path.read_text(encoding="utf-8"))
    cleaned = 0
    for f in fc["features"]:
        p = f["properties"]
        if p.get("www"):
            n = normalize(p["www"])
            if n != p["www"]:
                cleaned += 1
            if n is None:
                del p["www"]
            else:
                p["www"] = n
    urls = sorted({f["properties"]["www"] for f in fc["features"] if f["properties"].get("www")})
    with ThreadPoolExecutor(workers) as ex:
        results = dict(zip(urls, ex.map(check, urls)))
    stat = {"siistitty": cleaned, "osoitteita": len(urls), "ok": 0, "kuollut": 0, "epavarma": 0, "poistettu_kohteilta": 0}
    for u, (r, _, _) in results.items():
        stat[{"ok": "ok", "dead": "kuollut", "unknown": "epavarma"}[r]] += 1
    # Diagnostiikka: syyt ja verkkotunnukset (stderr, ei tulosteeseen)
    from collections import Counter

    why = Counter(w for r, _, w in results.values() if r != "ok")
    print("syyt:", dict(why.most_common(12)), file=sys.stderr)
    hosts: dict[str, Counter] = {}
    for u, (r, _, _) in results.items():
        hosts.setdefault(urlsplit(u).hostname or "?", Counter())[r] += 1
    top = sorted(hosts.items(), key=lambda kv: -sum(kv[1].values()))[:10]
    print("verkkotunnukset:", {h: dict(c) for h, c in top}, file=sys.stderr)
    for u, (r, _, w) in list(results.items()):
        if r == "dead" and "luontoon.fi" in u:
            print("  luontoon kuollut:", w, u, file=sys.stderr)
            break
    for f in fc["features"]:
        p = f["properties"]
        u = p.get("www")
        if not u:
            continue
        r, final, _ = results[u]
        if r == "dead":
            del p["www"]
            stat["poistettu_kohteilta"] += 1
        elif r == "ok":
            p["www"] = final
    path.write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return stat


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("geojson", type=Path)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    stat = run(a.geojson, a.workers)
    print(json.dumps(stat, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
