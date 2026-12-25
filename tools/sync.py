"""Detect upstream changes and rebuild what changed.

One run:

1. Load the state the published catalog was built from (``--from-published``
   fetches it from the bucket's sync/ folder, as CI does).
2. Read ``/collections`` of the WorldPop STAC API: one request with every
   country's ``last_modified``. A country whose ``last_modified`` moved, or
   that is new, is re-harvested (its items, about 80, in one or two pages).
   At most ``--max-countries`` per run; the rest stay in ``pending`` for the
   next run.
3. HEAD every file of a re-harvested country, and every file the state has
   no record of. A file whose size or ETag changed loses its sha256; files of
   the hashed products (population, Degree of Urbanisation) are re-hashed by
   download, up to ``--hash-gb`` per run. The rest wait for the next run.
4. HEAD the 16 global population mosaics and the global age and sex files
   the WorldPop Hub lists. A changed mosaic is re-converted to a COG.
5. Rebuild the overview whose 2025 source changed, then the whole tree.
6. List WorldPop's release folders and the R2025A ``global/`` folder, and
   report anything new as a notice. New products are never added
   automatically: a person reviews them first.

It writes ``changed=true|false`` to ``$GITHUB_OUTPUT`` and a summary to
work/sync/summary.json. It never uploads (tools/publish.py and
tools/publish_state.py do, in that order).

    python tools/sync.py --from-published           # CI
    python tools/sync.py --dry-run                  # report what is due, change nothing
    python tools/sync.py --force                    # re-harvest every country
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upstream  # noqa: E402
from common import (CATALOG, CENSUS_SOURCES, DATA, GLOBAL, HUB, PRODUCTS, RELEASE_STATEMENT,  # noqa: E402
                    STATE_FILE, WORK, YEARS, load_state, save_state)

SUMMARY = WORK / "sync" / "summary.json"
PY = sys.executable
HASHED = {cid for cid, p in PRODUCTS.items() if p["hashed"]}
# Release folders already on the server when this mirror was built. R2024A and
# R2024B are earlier releases this mirror does not carry; a new folder is a
# new release to review.
KNOWN_RELEASES = {"R2024A", "R2024B", "R2025A"}
KNOWN_GLOBAL = {"cog/", "geozarr/"}


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def empty_state() -> dict:
    return {"synced": None, "api": {}, "items": {}, "files": {}, "global": {}, "overviews": {},
            "pending": [], "notices": []}


def hub_age_sex_files() -> dict[str, list[str]]:
    alias = "G2_MOS_Age_R25A_1km"
    out = {}
    for rec in upstream.get_json(f"{HUB}/rest/data/age_structures/{alias}")["data"]:
        d = upstream.get_json(f"{HUB}/rest/data/age_structures/{alias}?id={rec['id']}")["data"]
        out[str(d["popyear"])] = sorted(d["files"])
    return out


def changed(old: dict | None, new: dict) -> bool:
    if not old or old.get("status") == 404:
        return new.get("status") != 404
    return (old.get("size"), old.get("etag")) != (new.get("size"), new.get("etag"))


def products_of(state: dict) -> dict[str, str]:
    """href -> collection id, for every country file."""
    out = {}
    for recs in state["items"].values():
        for rec in recs:
            for a in rec["assets"].values():
                out[a["href"]] = rec["product"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-harvest every country")
    ap.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    ap.add_argument("--max-countries", type=int, default=40)
    ap.add_argument("--hash-gb", type=float, default=20.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cache", type=Path, help="folder of downloads laid out as data.worldpop.org")
    ap.add_argument("--stac-cache", type=Path, help="folder of <ISO>.json raw item lists (seeding)")
    ap.add_argument("--files-cache", type=Path, nargs="*", default=[],
                    help="JSONL file records to prefill (seeding)")
    args = ap.parse_args()

    if args.from_published:
        import build_catalog
        try:
            build_catalog.download_published()
        except Exception as exc:  # first run: nothing published yet
            print(f"no published state ({exc}); starting empty")
    state = load_state() if STATE_FILE.exists() else empty_state()
    for path in args.files_cache:
        for line in open(path):
            r = json.loads(line)
            if "error" not in r:
                state["files"].setdefault(r.pop("href"), r)
    cache = ["--cache", str(args.cache)] if args.cache else []
    summary = {"harvested": [], "removed_countries": [], "files_changed": 0, "hashed_bytes": 0,
               "global_rebuilt": [], "overviews": [], "notices": [], "pending": []}

    # 2. Countries
    cols = {c["id"]: c for c in upstream.collections()}
    due = [iso for iso, c in sorted(cols.items())
           if args.force or iso in state.get("pending", [])
           or state["api"].get(iso, {}).get("last_modified") != c.get("last_modified")]
    gone = sorted(set(state["api"]) - set(cols))
    if gone:
        summary["removed_countries"] = gone  # kept at their last state
    todo, later = due[:args.max_countries], due[args.max_countries:]
    print(f"{len(cols)} API collections, {len(due)} due, {len(todo)} this run", flush=True)
    if args.dry_run:
        print(json.dumps({"due": due, "removed": gone}, indent=1))
        return 0
    recheck = set()
    for iso in todo:
        raw_path = args.stac_cache / f"{iso}.json" if args.stac_cache else None
        feats = json.loads(raw_path.read_text()) if raw_path and raw_path.exists() else upstream.items(iso)
        recs = [r for r in (upstream.normalize(f, iso) for f in feats) if r]
        old = {a["href"] for rec in state["items"].get(iso, []) for a in rec["assets"].values()}
        state["items"][iso] = sorted(recs, key=lambda r: r["id"])
        c = cols[iso]
        state["api"][iso] = {"title": c.get("title"), "last_modified": c.get("last_modified")}
        new = {a["href"] for rec in recs for a in rec["assets"].values()}
        # A seeded run trusts the cache; otherwise a re-harvested country is re-checked.
        recheck |= new if not args.files_cache else (new - old - set(state["files"]))
        summary["harvested"].append(iso)
    state["pending"] = later
    summary["pending"] = later

    # 3. Files: HEAD what is new or re-harvested, then hash within the budget.
    product = products_of(state)
    docs = [RELEASE_STATEMENT, CENSUS_SOURCES]
    heads = sorted((recheck | {h for h in product if h not in state["files"]}
                    | {d for d in docs if d not in state["files"]}))
    if args.files_cache:
        heads = [h for h in heads if h not in state["files"]]
    print(f"HEAD {len(heads)} files", flush=True)
    for href, info in upstream.map_bounded(upstream.head, heads, args.workers):
        old = state["files"].get(href)
        if changed(old, info) or old is None:
            summary["files_changed"] += 1
            state["files"][href] = info
    budget = int(args.hash_gb * 1e9)
    need = sorted(h for h, cid in product.items()
                  if cid in HASHED and state["files"].get(h, {}).get("size")
                  and not state["files"][h].get("sha256"))
    need += [d for d in docs if not state["files"].get(d, {}).get("sha256")]
    batch, total = [], 0
    for h in need:
        size = state["files"].get(h, {}).get("size", 0)
        if total + size > budget:
            continue
        batch.append(h)
        total += size
    print(f"hash {len(batch)} files ({total / 1e9:.1f} GB); {len(need) - len(batch)} wait", flush=True)
    for href, info in upstream.map_bounded(upstream.fetch, batch, args.workers):
        state["files"][href] = info
        summary["hashed_bytes"] += info.get("size", 0)
    summary["unhashed_backlog"] = len(need) - len(batch)

    # 4. Global mosaics
    rebuild_years = []
    for year in YEARS:
        href = GLOBAL["source"].format(year=year)
        info = upstream.head(href)
        g = state["global"].setdefault(str(year), {})
        if changed(state["files"].get(href), info) or not g.get("cog"):
            rebuild_years.append(year)
    try:
        hub = hub_age_sex_files()
    except Exception as exc:
        hub = {}
        print(f"the WorldPop Hub age and sex list could not be read ({exc}); kept as published")
    for year, files in hub.items():
        g = state["global"].setdefault(year, {})
        g["age_sex"] = files
        missing = [h for h in files if h not in state["files"]]
        for href, info in upstream.map_bounded(upstream.head, missing, args.workers):
            state["files"][href] = info
            summary["files_changed"] += 1
    if rebuild_years:
        save_state(state)
        subprocess.run([PY, str(Path(__file__).parent / "make_global_cogs.py"), "--force",
                        "--years", *map(str, rebuild_years), *cache], check=True)
        state = load_state()
        summary["global_rebuilt"] = rebuild_years

    # 5. Overviews whose 2025 inputs changed (or are missing).
    themes = set()
    if 2025 in rebuild_years or "population" not in state["overviews"]:
        themes.add("population")
    if any(h in recheck for h in state["global"].get("2025", {}).get("age_sex", [])) \
            or "under5" not in state["overviews"]:
        themes.add("under5")
    dug2025 = {rec["assets"]["grid_l2"]["href"] for recs in state["items"].values()
               for rec in recs if rec["product"] == "degree-of-urbanisation"
               and rec["year"] == 2025 and "grid_l2" in rec["assets"]}
    if dug2025 & recheck or "dug" not in state["overviews"]:
        themes.add("dug")

    # 6. Notices: new releases or global products are reported, not added.
    for base, known in ((f"{DATA}/GIS/Population/Global_2015_2030/", KNOWN_RELEASES),
                        (f"{DATA}/GIS/Population/Global_2015_2030/R2025A/global/", KNOWN_GLOBAL)):
        try:
            names = {n.rstrip("/") + ("/" if n.endswith("/") else "") for n in upstream.listing(base)}
            new = sorted(n for n in names if n.rstrip("/") not in {k.rstrip("/") for k in known})
            if new:
                summary["notices"].append(f"new upstream folders under {base}: {new}")
        except Exception as exc:  # a transient failure; the next run lists again
            print(f"could not list {base}: {exc}")
    for sub in ("cog/4326/3ss/", "cog/4326/30ss/", "geozarr/v3/4326/3ss/"):
        base = f"{DATA}/GIS/Population/Global_2015_2030/R2025A/global/{sub}"
        try:
            names = upstream.listing(base)
            if names:
                summary["notices"].append(f"WorldPop now publishes files in {base}: {names[:10]}")
        except Exception:
            pass

    # Report each notice once: the state remembers what it already reported.
    seen = set(state.get("notices", []))
    summary["notices"] = [n for n in summary["notices"] if n not in seen]
    state["notices"] = sorted(seen | set(summary["notices"]))
    did_change = bool(summary["notices"] or summary["harvested"] or summary["files_changed"] or summary["hashed_bytes"]
                      or rebuild_years or args.force or state.get("synced") is None)
    if did_change:
        state["synced"] = now()
        lm = [c.get("last_modified") for c in state["api"].values() if c.get("last_modified")]
        state["source_updated"] = (max(lm)[:19] + "Z") if lm else None
        save_state(state)
        for theme in sorted(themes):
            subprocess.run([PY, str(Path(__file__).parent / "make_overview.py"), theme, *cache],
                           check=True)
            summary["overviews"].append(theme)
        state = load_state()
        import build_catalog
        build_catalog.build()
        if summary["overviews"]:
            from build_catalog import OVERVIEW_THEME
            dirs = [str(CATALOG / c) for c, t in OVERVIEW_THEME.items() if t in summary["overviews"]]
            subprocess.run([PY, str(Path(__file__).parent / "make_thumbnail.py"), *dirs], check=True)
            build_catalog.build()
    summary["changed"] = did_change
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=1))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"changed={'true' if did_change else 'false'}\n")
            out.write(f"notices={json.dumps(summary['notices'])}\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "harvested"}, indent=1))
    print(f"changed={did_change} harvested={len(summary['harvested'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
