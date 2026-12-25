"""Read WorldPop's STAC API and file server, politely.

The STAC API (api.stac.worldpop.org) has one collection per country. Each
collection's items are that country's files for one product and one year.
The files are on data.worldpop.org, an Apache server that ignores HTTP Range
requests and sends no CORS headers. Its ETag is Apache's inode-size-mtime
string, not a content hash, so a sha256 needs a full download.

Every request goes through one ``requests.Session`` per thread, with
retries and backoff on errors and 503s (the server answers 503 under load).
Concurrency is the caller's choice; keep it at a handful of workers.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

import requests

from common import API, DATA, RELEASE, USER_AGENT, YEARS, product_of

_ISO3 = re.compile(r"^[A-Z]{3}$")

_local = threading.local()
ATTEMPTS = 7


def session() -> requests.Session:
    if not hasattr(_local, "s"):
        s = requests.Session()
        s.headers["User-Agent"] = USER_AGENT
        _local.s = s
    return _local.s


def _retry(fn):
    err = None
    for i in range(ATTEMPTS):
        try:
            return fn()
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                raise
            err = e
        except (requests.RequestException, IOError) as e:
            err = e
        time.sleep(min(60, 2 ** i))
    raise RuntimeError(f"gave up after {ATTEMPTS} attempts: {err}")


def get_json(url: str):
    def go():
        r = session().get(url, timeout=120)
        r.raise_for_status()
        return r.json()
    return _retry(go)


def collections() -> list[dict]:
    """Every country collection of the STAC API (one request, no paging)."""
    d = get_json(f"{API}/collections")
    cols = d["collections"]
    if d.get("numberMatched") not in (None, len(cols)):
        raise RuntimeError(f"/collections matched {d['numberMatched']} but returned {len(cols)}")
    ids = [c["id"] for c in cols]
    if len(ids) != len(set(ids)):
        raise RuntimeError(f"/collections lists {sorted({i for i in ids if ids.count(i) > 1})} twice")
    return cols


def items(cid: str) -> list[dict]:
    """Every item of one collection.

    Fails if a page holds fewer features than its numberReturned, or the pages
    do not add up to numberMatched. WorldPop's API reports numberReturned but
    not numberMatched (checked December 2026), so a listing cut short between
    pages is not detectable here; the sync never deletes on a listing's word,
    so such a listing only delays an update."""
    url, feats, matched = f"{API}/collections/{cid}/items?limit=100", [], None
    while url:
        d = get_json(url)
        if "numberReturned" in d and int(d["numberReturned"]) != len(d["features"]):
            raise IOError(f"{cid}: a page says {d['numberReturned']} items and holds {len(d['features'])}")
        feats += d["features"]
        matched = d.get("numberMatched", d.get("context", {}).get("matched", matched))
        url = next((link["href"] for link in d.get("links", []) if link.get("rel") == "next"),
                   None)
        time.sleep(0.2)
    if matched is not None and len(feats) != int(matched):
        raise IOError(f"{cid}: the API matched {matched} items and returned {len(feats)}")
    if len({f["id"] for f in feats}) != len(feats):
        raise IOError(f"{cid}: the API returned duplicate items")
    return feats


def head(href: str) -> dict:
    """Size, ETag and Last-Modified of one file; {"status": 404} when missing."""
    def go():
        r = session().head(href, timeout=60, allow_redirects=True)
        if r.status_code == 404:
            return {"status": 404}
        r.raise_for_status()
        return {"size": int(r.headers["Content-Length"]), "etag": r.headers.get("ETag"),
                "last_modified": r.headers.get("Last-Modified")}
    try:
        return _retry(go)
    except requests.HTTPError:
        return {"status": 404}


def cached(href: str, cache, etag: str | None):
    """A cached download of ``href`` and its record, or (None, None).

    A copy counts only when its ``.meta.json`` (written at download time with
    the response's ETag and the sha256 of the bytes) names the ETag the server
    reports now and the bytes still hash to it. Anything else is stale.
    """
    if not cache or not etag:
        return None, None
    p = Path(cache) / href.split("data.worldpop.org/", 1)[1]
    meta = Path(str(p) + ".meta.json")
    if not (p.exists() and meta.exists()):
        return None, None
    rec = json.loads(meta.read_text())
    if rec.get("etag") != etag or rec.get("size") != p.stat().st_size:
        return None, None
    d = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            d.update(chunk)
    if d.hexdigest() != rec.get("sha256"):
        return None, None
    return p, {k: rec.get(k) for k in ("size", "sha256", "etag", "last_modified")}


def fetch(href: str, dest=None) -> dict:
    """Download one file whole and return its size, sha256, ETag and Last-Modified.

    ``dest`` (a path) keeps the bytes; otherwise they are only hashed.
    """
    def go():
        with session().get(href, timeout=300, stream=True) as r:
            if r.status_code == 404:
                return {"status": 404}
            r.raise_for_status()
            d, n = hashlib.sha256(), 0
            out = open(str(dest) + ".part", "wb") if dest else None
            try:
                for chunk in r.iter_content(1 << 20):
                    d.update(chunk)
                    n += len(chunk)
                    if out:
                        out.write(chunk)
            finally:
                if out:
                    out.close()
            if n != int(r.headers["Content-Length"]):
                raise IOError(f"short read of {href}: {n} bytes")
            if dest:
                import os
                os.replace(str(dest) + ".part", dest)
            return {"size": n, "sha256": d.hexdigest(), "etag": r.headers.get("ETag"),
                    "last_modified": r.headers.get("Last-Modified")}
    return _retry(go)


def map_bounded(fn, args, workers: int = 4):
    with ThreadPoolExecutor(workers) as ex:
        yield from zip(args, ex.map(fn, args))


class _Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.names = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if href and not href.startswith(("?", "/", "http")):
                self.names.append(href)


def listing(url: str) -> list[str]:
    """Names in an Apache directory index (sub-folders end in "/")."""
    def go():
        r = session().get(url, timeout=60)
        r.raise_for_status()
        return r.text
    p = _Listing()
    p.feed(_retry(go))
    return sorted(set(p.names))


# --------------------------------------------------------------- normalizing

_YEAR_SUFFIX = re.compile(r"_(20\d\d)$")
_KEY_RENAME = {"arch": "archive", "total_F": "total_female", "total_M": "total_male"}


def asset_key(key: str) -> str:
    key = _YEAR_SUFFIX.sub("", key)
    return _KEY_RENAME.get(key, key)


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def normalize(feature: dict, collection_id: str) -> dict | None:
    """The parts of one upstream item this catalog uses, or None if it is out of scope.

    In scope: a known product of the R2025A release for a year from 2015 to
    2030, with at least one file on data.worldpop.org. Anything else (another
    release, a new product) is left to the sync, which reports it.
    """
    p = feature["properties"]
    cid = product_of(p.get("project"), p.get("resolution"))
    if cid is None or p.get("Release") != RELEASE or int(p.get("year") or 0) not in YEARS:
        return None
    iso3 = p.get("Alpha-3 code") or collection_id
    if not _ISO3.match(str(iso3)):
        raise ValueError(f"{feature['id']}: unexpected country code {iso3!r}")
    is_moll = "moll" in str(p.get("projection:proj4", ""))
    origin, px = p.get("data:origin"), p.get("data:pixel_size")
    grid = None
    if origin and px and p.get("data:width") and p.get("data:height"):
        grid = {"code": "ESRI:54009" if is_moll else "EPSG:4326",
                "shape": [int(p["data:height"]), int(p["data:width"])],
                "transform": [px[0], 0.0, origin[0], 0.0, -abs(px[1]), origin[1]]}
    stats = {k: _num(p.get(f"stats:{s}")) for k, s in
             (("minimum", "min"), ("maximum", "max"), ("mean", "mean"), ("stddev", "std_dev"))}
    stats = {k: v for k, v in stats.items() if v is not None}
    assets = {}
    for key, a in feature["assets"].items():
        if not a["href"].startswith(DATA + "/"):
            continue  # the API's dynamic thumbnails are not files
        k = asset_key(key)
        if not re.fullmatch(r"[a-z0-9_]+", k, re.I):
            raise ValueError(f"{feature['id']}: unexpected asset key {key!r}")
        if k in assets:
            raise ValueError(f"{feature['id']}: two assets normalize to {k!r}")
        assets[k] = {"href": a["href"], "title": a.get("title"), "type": a.get("type"),
                     "roles": a.get("roles") or ["data"],
                     **({"description": a["description"]} if a.get("description") else {})}
    if not assets:
        return None
    return {
        "id": feature["id"],
        "product": cid,
        "iso3": iso3,
        "country": p.get("name"),
        "year": int(p["year"]),
        "datetime": p["datetime"],
        "bbox": feature["bbox"],
        "geometry": feature["geometry"],
        "release": p.get("Release"),
        "version": p.get("Version"),
        "doi": p.get("Digital Object Identifier (DOI)"),
        "citation": (p.get("coordinate_reference_system:citation") or "").strip() or None,
        "title": p.get("title"),
        "grid": grid,
        "data_type": p.get("data:data_type"),
        "nodata": _num(p.get("data:nodata_value")),
        "stats": stats,
        "assets": assets,
    }
