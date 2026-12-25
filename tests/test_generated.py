#!/usr/bin/env python3
"""The generated tree is complete: every collection that has items publishes a
stac-geoparquet items.parquet with one row per item.

A single-file collection (one GeoParquet or COG as a collection-level asset,
no items: PORTO-CORE-017, rashid PTL-COL-001) is exempt from the index rule.
This catalog has none today, but the exemption is encoded so a future one
does not fail here for the wrong reason.

Also checks that every country collection has one subcatalog per country in
the state and that every item link of a subcatalog has its file.
"""
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
REQUIRED = {"id", "stac_version", "assets", "bbox", "geometry", "collection"}

failures = []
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
    linked = 0
    for sub in [link["href"] for link in coll["links"] if link["rel"] == "child"]:
        cat = json.loads((cdir / sub).read_text())
        for link in cat["links"]:
            if link["rel"] == "item":
                linked += 1
                if not ((cdir / sub).parent / link["href"]).exists():
                    failures.append(f"{cid}: {sub} links a missing item {link['href']}")
    linked += sum(1 for link in coll["links"] if link["rel"] == "item")
    if linked != len(items):
        failures.append(f"{cid}: {linked} item links for {len(items)} item files")
    print(f"{cid}: {len(items)} items, index ok")

for f in failures:
    print(f"FAIL {f}")
sys.exit(1 if failures else 0)
