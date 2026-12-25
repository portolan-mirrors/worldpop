#!/usr/bin/env python3
"""The generated tree is complete: every collection that has items publishes a
stac-geoparquet items.parquet with one row per item.

A single-file collection (one GeoParquet or COG as a collection-level asset,
no items: PORTO-CORE-017, rashid PTL-COL-001) is exempt from the index rule.
This catalog has none today, but the exemption is encoded so a future one
does not fail here for the wrong reason.

Also checks the tree against the state it was built from, independently of
the generator: each country collection holds exactly the state's records of
that product that have at least one file upstream, one subcatalog per
country; and every item is linked exactly once, by a link that resolves.
"""
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from common import PRODUCTS, STATE_FILE, load_state  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection"}

failures = []
state = load_state() if STATE_FILE.exists() else None
if state is None:
    failures.append(f"no {STATE_FILE}: build the tree first (tools/build_catalog.py --from-published)")


def usable(href: str) -> bool:
    info = state["files"].get(href) or {}
    return bool(info.get("size")) and info.get("status") != 404


def expected(cid: str) -> dict[str, set[str]] | None:
    """Country folder -> item ids the state calls for, or None (global)."""
    if state is None or cid not in PRODUCTS:
        return None
    out: dict[str, set[str]] = {}
    for iso, recs in state["items"].items():
        for rec in recs:
            if rec["product"] == cid and any(usable(a["href"]) for a in rec["assets"].values()):
                out.setdefault(iso.lower(), set()).add(rec["id"])
    return out


root = json.loads((CATALOG / "catalog.json").read_text())
children = [link["href"] for link in root["links"] if link["rel"] == "child"]
if not children:
    failures.append("the root catalog has no child collection")


def item_files(cdir: Path) -> list[Path]:
    return [p for p in cdir.rglob("*.json") if p.stem == p.parent.name
            and p.parent != cdir and p.name != "catalog.json"]


for href in children:
    cpath = (CATALOG / href).resolve()
    cdir = cpath.parent
    coll = json.loads(cpath.read_text())
    cid = coll["id"]
    items = item_files(cdir)
    if not items:
        data = [a for a in coll.get("assets", {}).values() if "data" in a.get("roles", [])]
        if len(data) == 1:
            continue  # single-file collection: no items, so no index
        failures.append(f"{cid}: no items and no single data asset")
        continue
    parquet = cdir / "items.parquet"
    if not parquet.exists():
        failures.append(f"{cid}: items.parquet is missing")
        continue
    if coll["assets"].get("items", {}).get("roles") != ["collection-mirror"]:
        failures.append(f"{cid}: no collection-mirror asset for items.parquet")
    table = pq.read_table(parquet)
    missing = REQUIRED - set(table.column_names)
    if missing:
        failures.append(f"{cid}: items.parquet lacks {sorted(missing)}")
    if table.num_rows != len(items):
        failures.append(f"{cid}: items.parquet has {table.num_rows} rows for {len(items)} items")
    ids = set(table.column("id").to_pylist())
    if ids != {p.stem for p in items}:
        failures.append(f"{cid}: items.parquet ids differ from the item files")
    want = expected(cid)
    subs = [link["href"] for link in coll["links"] if link["rel"] == "child"]
    if want is not None:
        all_ids = set().union(*want.values()) if want else set()
        if ids != all_ids:
            failures.append(f"{cid}: {len(all_ids - ids)} items of the state are missing, "
                            f"{len(ids - all_ids)} are not in the state")
        folders = {Path(sub).parent.name for sub in subs}
        if folders != set(want):
            failures.append(f"{cid}: country subcatalogs {sorted(folders ^ set(want))[:5]} differ from the state")
    linked = []
    for sub in subs:
        cat = json.loads((cdir / sub).read_text())
        here = set()
        for link in cat["links"]:
            if link["rel"] == "item":
                target = ((cdir / sub).parent / link["href"]).resolve()
                linked.append(target)
                if not target.exists():
                    failures.append(f"{cid}: {sub} links a missing item {link['href']}")
                else:
                    item = json.loads(target.read_text())
                    here.add(item["id"])
                    iso = Path(sub).parent.name
                    if str(item["properties"].get("worldpop:iso3", "")).lower() != iso:
                        failures.append(f"{cid}: {sub} links {item['id']} of another country")
        if want is not None and here != want.get(Path(sub).parent.name, set()):
            failures.append(f"{cid}: {sub} does not link exactly its country's items")
    linked += [(cdir / link["href"]).resolve() for link in coll["links"] if link["rel"] == "item"]
    if len(linked) != len(set(linked)):
        failures.append(f"{cid}: {len(linked) - len(set(linked))} duplicate item links")
    if set(linked) != {p.resolve() for p in items}:
        failures.append(f"{cid}: the item links and the item files differ")
    print(f"{cid}: {len(items)} items, index ok")

for f in failures:
    print(f"FAIL {f}")
sys.exit(1 if failures else 0)
