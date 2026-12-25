#!/usr/bin/env python3
"""Offline checks of the sync's change detection and normalization.

No network: the upstream calls are replaced by fixtures. Covers what decides
whether a run rebuilds anything:

- upstream.normalize keeps WorldPop's grid, drops the API's dynamic
  thumbnails, and strips the year from asset keys;
- sync.changed treats a new file, a size change and an ETag change as a
  change, and an identical HEAD as none;
- sync.products_of maps every country file to its collection.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sync  # noqa: E402
import upstream  # noqa: E402

failures = []


def check(cond: bool, what: str) -> None:
    if not cond:
        failures.append(what)


feature = {
    "id": "rwa_agesex_2025_CN_100m_R2025A_v1",
    "bbox": [28.86, -2.84, 30.9, -1.05],
    "geometry": {"type": "Point", "coordinates": [29.9, -1.9]},
    "properties": {
        "project": "Age and Sex Structures", "resolution": "100m", "year": 2025,
        "datetime": "2025-01-01T00:00:00Z", "name": "Rwanda", "Alpha-3 code": "RWA",
        "Release": "R2025A", "Version": "v1", "title": "Rwanda, Age and Sex Structures in 2025",
        "data:origin": [28.86, -1.05], "data:pixel_size": [0.00083333333, 0.00083333333],
        "data:width": 2444, "data:height": 2150, "data:data_type": "float32",
        "data:nodata_value": -99999.0, "projection:proj4": "+proj=longlat +datum=WGS84",
    },
    "assets": {
        "thumbnail": {"href": "https://api.stac.worldpop.org/thumbnails/items/x", "roles": ["overview"]},
        "male_00_2025": {"href": "https://data.worldpop.org/GIS/a/rwa_m_00_2025.tif", "roles": ["data"]},
        "total_F_2025": {"href": "https://data.worldpop.org/GIS/a/rwa_T_F_2025.tif", "roles": ["data"]},
        "arch": {"href": "https://data.worldpop.org/GIS/a/rwa.zip", "roles": ["data", "archive"]},
    },
}
rec = upstream.normalize(feature, "RWA")
check(rec["product"] == "age-sex-100m", f"product {rec['product']}")
check(set(rec["assets"]) == {"male_00", "total_female", "archive"}, f"keys {sorted(rec['assets'])}")
check(rec["grid"]["code"] == "EPSG:4326" and rec["grid"]["shape"] == [2150, 2444], "grid")
check(rec["grid"]["transform"][4] < 0, "north-up transform")
check(upstream.normalize({**feature, "properties": {**feature["properties"], "project": "Births"}},
                         "RWA") is None, "an unknown product is skipped")

moll = {**feature, "properties": {**feature["properties"], "project": "Degree of Urbanisation",
                                  "resolution": None, "projection:proj4": "+proj=moll +lon_0=0"}}
check(upstream.normalize(moll, "RWA")["grid"]["code"] == "ESRI:54009", "Mollweide grid code")

old = {"size": 10, "etag": '"a-1"'}
check(sync.changed(None, old), "a new file is a change")
check(not sync.changed(old, dict(old)), "an identical HEAD is no change")
check(sync.changed(old, {"size": 11, "etag": '"a-1"'}), "a size change is a change")
check(sync.changed(old, {"size": 10, "etag": '"b-1"'}), "an ETag change is a change")
check(sync.changed({"status": 404}, old), "a file that reappears is a change")

other = {**feature, "properties": {**feature["properties"], "Release": "R2026A"}}
check(upstream.normalize(other, "RWA") is None, "another release is left out")
check(upstream.normalize({**feature, "assets": {"thumbnail": feature["assets"]["thumbnail"]}},
                         "RWA") is None, "an item with no data.worldpop.org file is left out")

# Which countries a run re-harvests.
cols = {"RWA": {"last_modified": "2026-01-01"}, "KEN": {"last_modified": "2026-01-01"},
        "NEW": {}}
st = {"api": {"RWA": {"last_modified": "2026-01-01"}, "KEN": {"last_modified": "2025-01-01"}},
      "pending": []}
check(sync.due_countries(cols, st, False) == ["KEN", "NEW"],
      "a changed country and a new one without last_modified are due")
check(sync.due_countries(cols, {**st, "pending": ["RWA"]}, False) == ["KEN", "NEW", "RWA"],
      "a pending country is due again")
check(sync.due_countries(cols, st, True) == ["KEN", "NEW", "RWA"], "force harvests all")

check(sync.band_of("https://x/global_t_00_2025_CN_1km_R2025A_UA_v1.tif", "2025") == "total_00",
      "a Hub file's band is its asset key")
try:
    sync.band_of("https://x/global_m_05_2024_CN_1km_R2025A_UA_v1.tif", "2025")
    check(False, "a file of another year under 2025 is refused")
except ValueError:
    pass

# The removal check: what was listed or available and is not any more.
st0 = {"items": {"RWA": [rec]}, "files": {a["href"]: {"size": 1} for a in rec["assets"].values()},
       "global": {}}
listed, usable = sync.inventory(st0)
check(listed == usable == {"RWA age-sex-100m 2025"}, f"inventory {listed} {usable}")
st1 = {**st0, "files": {h: {"status": 404} for h in st0["files"]}}
check(sync.inventory(st1)[1] == set(), "an item whose files are all 404 is not available")
check(sync.digest(["b", "a"]) == sync.digest(["a", "b"]), "the digest ignores order")

# A cached download counts only for the ETag the server reports now.
import hashlib, json, tempfile  # noqa: E401,E402
with tempfile.TemporaryDirectory() as tmp:
    href = "https://data.worldpop.org/GIS/x/a.tif"
    f = Path(tmp) / "GIS/x/a.tif"
    f.parent.mkdir(parents=True)
    f.write_bytes(b"abc")
    meta = {"size": 3, "sha256": hashlib.sha256(b"abc").hexdigest(), "etag": '"e1"'}
    Path(str(f) + ".meta.json").write_text(json.dumps(meta))
    check(upstream.cached(href, tmp, '"e1"')[0] == f, "a current cached copy is used")
    check(upstream.cached(href, tmp, '"e2"')[0] is None, "a cached copy of an old ETag is not")
    f.write_bytes(b"abd")
    check(upstream.cached(href, tmp, '"e1"')[0] is None, "a cached copy with other bytes is not")

state = {"items": {"RWA": [rec]}}
check(sync.products_of(state) == {a["href"]: "age-sex-100m" for a in rec["assets"].values()},
      "products_of maps each file to its collection")

for f in failures:
    print(f"FAIL {f}")
print("sync checks ok" if not failures else "")
sys.exit(1 if failures else 0)
