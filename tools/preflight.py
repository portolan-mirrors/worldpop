"""Refuse to publish a catalog tree that is not complete and self-consistent.

tools/publish.py calls ``problems()`` before any upload, dry run included:

* the root is the WorldPop catalog and no ``TODO(setup)`` survives;
* every collection directory under catalog/ is a child of the root;
* the state has no pending country (a sync that stopped half way);
* every child collection declares its ``items`` and ``overview`` assets and
  has its generated ``items.parquet``;
* every local file a collection or global item declares (items.parquet,
  overview.tif, thumbnail.png, the style, the global COGs) matches the
  declared size and sha256. A tree built from the published state has no
  local overview or COG, which is fine: nothing is uploaded for them, and
  the state records them as published. Every other local asset (index,
  style, thumbnail) must be on disk.

    python tools/preflight.py      # prints the problems, exits 1 if any
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CATALOG, STATE_FILE, load_state, multihash, sha256_file  # noqa: E402

REQUIRED_ASSETS = ("items", "overview")


def check_local(owner: str, base: Path, assets: dict, out: list[str],
                hosted: set[str] = frozenset()) -> None:
    """``hosted``: (path under catalog/, checksum) of each raster the published
    state records; a tree rebuilt from that state may lack those on disk."""
    for key, asset in assets.items():
        href = asset.get("href", "")
        if not isinstance(href, str) or not href.strip():
            out.append(f"{owner}: the {key} asset has no usable href")
            continue
        if "://" in href:
            continue
        local = (base / href).resolve()
        if not local.exists():
            rel = local.relative_to(CATALOG.resolve()).as_posix() \
                if local.is_relative_to(CATALOG.resolve()) else None
            if (rel, asset.get("file:checksum")) not in hosted:
                out.append(f"{owner}: {href} is declared but not on disk")
            continue
        if not local.is_file():
            out.append(f"{owner}: the {key} asset points at {href}, which is not a file")
            continue
        size = local.stat().st_size
        if asset.get("file:size") not in (None, size):
            out.append(f"{owner}: {href} is {size} bytes, declared {asset['file:size']}")
        elif not asset.get("file:checksum"):
            out.append(f"{owner}: {href} is on disk but has no file:checksum")
        elif asset["file:checksum"] != multihash(sha256_file(local)):
            out.append(f"{owner}: {href} does not match its file:checksum (stale local copy?)")


def published_rasters() -> set[tuple[str, str]]:
    """(path, checksum) of the overviews and COGs the *published* state
    records: the only files that may be absent locally, because the bucket
    already holds those bytes at that path. Nothing published: empty."""
    import gzip
    import urllib.error
    import urllib.request
    from common import PUBLIC
    try:
        with urllib.request.urlopen(f"{PUBLIC}/sync/state.json.gz", timeout=120) as r:
            pub = json.loads(gzip.decompress(r.read()))
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            return set()
        raise
    from build_catalog import OVERVIEW_THEME
    from common import GLOBAL
    out = set()
    for theme, o in pub.get("overviews", {}).items():
        for cid, t in OVERVIEW_THEME.items():
            if t == theme and o.get("sha256"):
                out.add((f"{cid}/overview.tif", multihash(o["sha256"])))
    for year, g in pub.get("global", {}).items():
        if g.get("cog", {}).get("sha256"):
            stem = GLOBAL["source"].format(year=year).rsplit("/", 1)[1][:-4]
            out.add((f"{GLOBAL['id']}/{stem}/{stem}.tif", multihash(g["cog"]["sha256"])))
    return out


def problems(base: Path = CATALOG, state_dir: Path | None = None) -> list[str]:
    out = []
    root_path = base / "catalog.json"
    if not root_path.exists():
        return [f"{root_path} is missing; run tools/build_catalog.py"]
    root = json.loads(root_path.read_text())
    if root.get("id") != "worldpop":
        out.append(f"the root catalog id is {root.get('id')!r}, not 'worldpop'")
    for name in ("catalog.json", "README.md", "AGENTS.md"):
        p = base / name
        if p.exists() and "TODO(setup)" in p.read_text():
            out.append(f"{name} still holds TODO(setup)")
    children = [link["href"] for link in root.get("links", []) if link.get("rel") == "child"]
    if not children:
        out.append("the root catalog has no child collection")
    linked = {(base / h).resolve().parent for h in children}
    for d in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        if d.resolve() not in linked:
            out.append(f"{d.name}/ is not a child of the root; rebuild the tree")
    hosted: set[str] = set()
    if state_dir is not None and STATE_FILE.exists():
        state = load_state()
        pending = state.get("pending")
        if pending:
            out.append(f"the state still waits for {len(pending)} countries; finish tools/sync.py")
        if state.get("build") != "complete":
            out.append("the state is from a sync that did not finish building; rerun tools/sync.py")
        hosted = published_rasters()
    for href in children:
        cpath = (base / href).resolve()
        if not cpath.exists():
            out.append(f"child {href} is missing")
            continue
        coll = json.loads(cpath.read_text())
        assets = coll.get("assets") or {}
        for key in REQUIRED_ASSETS:
            if not (assets.get(key) or {}).get("href"):
                out.append(f"{coll['id']}: no {key} asset; run tools/make_overview.py")
        if not (cpath.parent / "items.parquet").exists():
            out.append(f"{coll['id']}: items.parquet is missing; build the tree first")
        for name in ("overview.tif", "thumbnail.png"):
            key = {"overview.tif": "overview", "thumbnail.png": "thumbnail"}[name]
            if (cpath.parent / name).exists() and assets.get(key, {}).get("href") != f"./{name}":
                out.append(f"{coll['id']}: {name} is on disk but no {key} asset names it")
        check_local(coll["id"], cpath.parent, assets, out, hosted)
        # Items with hosted data (the global COGs): every item directly under
        # the collection, and every TIFF there must belong to one.
        for item_path in sorted(cpath.parent.glob("*/*.json")):
            if item_path.stem != item_path.parent.name:
                continue
            item = json.loads(item_path.read_text())
            if item.get("type") != "Feature":
                continue
            check_local(item["id"], item_path.parent, item.get("assets", {}), out, hosted)
        for tif in cpath.parent.glob("*/*.tif"):
            if not (tif.parent / f"{tif.parent.name}.json").exists():
                out.append(f"{coll['id']}: {tif.relative_to(base)} has no item")
    return out


def main() -> int:
    found = problems(CATALOG, STATE_FILE.parent)
    for p in found:
        print(f"FAIL {p}")
    if not found:
        print("preflight ok")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
