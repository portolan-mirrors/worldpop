"""Detect upstream changes and rebuild what changed.

One run:

1. Load the state the published catalog was built from (``--from-published``
   fetches it from the bucket's sync/ folder, as CI does).
2. Read ``/collections`` of the WorldPop STAC API: one request with every
   country's ``last_modified``. A country whose ``last_modified`` moved, or
   that is new, is re-harvested (its items, about 80, in one or two pages).
   Items of another release or an unknown product are left out and reported.
   A run that would remove a country, a country's product-year or a Hub
   band (no longer listed, or none of its files served) stops before
   anything is saved and prints a digest of that list; a person reviews it
   and reruns with ``--accept-changes DIGEST``, which applies exactly that
   list. An item or band listed twice always stops the run. A single file
   the server answers with 404 is dropped from its item and retried every
   run.
   ``--max-countries`` caps a local run; the rest stay in ``pending``, which a
   later local run (without ``--from-published``) resumes, and neither
   publisher accepts a state with pending countries. CI runs uncapped.
3. HEAD every file of a re-harvested country (``--force`` re-harvests every
   country but HEADs only files the state has no record of, unless
   ``--recheck-files``), and every file the state has no record of. A file whose size or ETag changed loses its sha256; files of
   the hashed products (population, Degree of Urbanisation) are re-hashed by
   download, up to ``--hash-gb`` per run. The rest wait for the next run.
4. HEAD the 16 global population mosaics and every global age and sex file
   the WorldPop Hub lists (about 960 HEADs). A changed mosaic is re-converted
   to a COG; a change in the Hub's list or a file's size or ETag is a change.
5. Rebuild each overview whose sources (2025 inputs, by ETag) differ from the
   ones it was drawn from, then the whole tree. The state is marked
   ``build: started`` until every output is written, and the publishers
   refuse it until it says ``complete``; a run that finds ``started`` rebuilds.
6. List WorldPop's release folders and the R2025A ``global/`` folder, and
   report anything new as a notice. New products are never added
   automatically: a person reviews them first.

It writes ``changed=true|false`` to ``$GITHUB_OUTPUT`` and a summary to
work/sync/summary.json. It never uploads (tools/publish.py and
tools/publish_state.py do, in that order).

    python tools/sync.py --from-published           # CI
    python tools/sync.py --dry-run                  # report due countries and mosaics, write nothing
    python tools/sync.py --from-published --bootstrap   # first run only: no state published yet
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
            "pending": []}


def hub_age_sex_files() -> dict[str, list[str]]:
    alias = "G2_MOS_Age_R25A_1km"
    out = {}
    for rec in upstream.get_json(f"{HUB}/rest/data/age_structures/{alias}")["data"]:
        d = upstream.get_json(f"{HUB}/rest/data/age_structures/{alias}?id={rec['id']}")["data"]
        # Several records for one year are merged; a band listed twice is
        # caught by the sync's duplicate check.
        out.setdefault(str(d["popyear"]), []).extend(d["files"])
    return {y: sorted(set(f)) for y, f in out.items()}


def digest(anomalies: list[str]) -> str:
    """Short fingerprint of a reviewed anomaly list: --accept-changes takes it,
    so a rerun applies exactly the changes a person reviewed, no others."""
    import hashlib
    return hashlib.sha256("\n".join(sorted(anomalies)).encode()).hexdigest()[:12]


def inventory(state: dict) -> tuple[set[str], set[str]]:
    """What the mirror lists, and what of it has a file the server has: every
    country product-year, and every global age and sex band."""
    def ok(h: str) -> bool:
        info = state["files"].get(h) or {}
        return bool(info.get("size")) and info.get("status") != 404
    listed, usable = set(), set()
    for iso, recs in state["items"].items():
        for rec in recs:
            key = f"{iso} {rec['product']} {rec['year']}"
            listed.add(key)
            if any(ok(a["href"]) for a in rec["assets"].values()):
                usable.add(key)
    for year, g in state["global"].items():
        for h in g.get("age_sex", []):
            key = f"global age and sex {year} {band_of(h, year)}"
            listed.add(key)
            if ok(h):
                usable.add(key)
    return listed, usable


def write_summary(summary: dict, did_change: bool) -> None:
    summary["changed"] = did_change
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=1))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"changed={'true' if did_change else 'false'}\n")
            out.write(f"notices={json.dumps(summary['notices'])}\n")


def band_of(href: str, year: str | None = None) -> str:
    """global_t_00_2025_CN_1km_R2025A_UA_v1.tif -> total_00, the asset key.
    With ``year``, a file named for another year raises ValueError."""
    parts = href.rsplit("/", 1)[1].split("_")
    if year is not None and parts[3] != str(year):
        raise ValueError(f"{href} is listed under {year}")
    return f"{ {'m': 'male', 'f': 'female', 't': 'total'}.get(parts[1], parts[1]) }_{parts[2]}"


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


def due_countries(cols: dict, state: dict, force: bool) -> list[str]:
    """Countries to re-harvest: new, changed, pending, or all when forced."""
    return [iso for iso, c in sorted(cols.items())
            if force or iso in state.get("pending", []) or iso not in state["api"]
            or state["api"][iso].get("last_modified") != c.get("last_modified")]


def load_published(bootstrap: bool, write: bool) -> dict:
    """The published state. A missing one (404) is an empty state only with
    --bootstrap; any other failure stops the run."""
    import urllib.error
    import build_catalog
    try:
        data = build_catalog.download_published(write=write)
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404) and bootstrap:
            print(f"no published state ({exc.code}); bootstrapping an empty one")
            return empty_state()
        raise SystemExit(f"could not read the published state: {exc}")
    except Exception as exc:  # noqa: BLE001 - a transport failure is never a first run
        raise SystemExit(f"could not read the published state: {exc}")
    import gzip
    return json.loads(gzip.decompress(data))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true")
    ap.add_argument("--bootstrap", action="store_true",
                    help="with --from-published: start empty if nothing is published")
    ap.add_argument("--force", action="store_true", help="re-harvest every country")
    ap.add_argument("--recheck-files", action="store_true",
                    help="with --force: HEAD every file of every country (about 500,000)")
    ap.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    ap.add_argument("--accept-changes", metavar="DIGEST",
                    help="apply the removals a stopped run listed under this digest")
    ap.add_argument("--max-countries", type=int, default=None, help="cap a local run")
    ap.add_argument("--hash-gb", type=float, default=20.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cache", type=Path, help="folder of downloads laid out as data.worldpop.org")
    ap.add_argument("--stac-cache", type=Path, help="folder of <ISO>.json raw item lists (seeding)")
    ap.add_argument("--files-cache", type=Path, nargs="*", default=[],
                    help="with --bootstrap: JSONL file records measured for this seed")
    args = ap.parse_args()
    if args.files_cache and not (args.bootstrap and not args.from_published):
        ap.error("--files-cache seeds a new state: use it with --bootstrap, not --from-published")

    if args.from_published:
        state = load_published(args.bootstrap, write=not args.dry_run)
    elif args.bootstrap:
        state = empty_state()
    elif STATE_FILE.exists():
        state = load_state()
    else:
        raise SystemExit(f"no {STATE_FILE}: use --from-published, or --bootstrap to start empty")
    unfinished = state.get("build") == "started"
    for path in args.files_cache:
        for line in open(path):
            r = json.loads(line)
            if "error" not in r:
                state["files"].setdefault(r.pop("href"), r)
    cache = ["--cache", str(args.cache)] if args.cache else []
    summary = {"harvested": [], "files_changed": 0, "hashed_bytes": 0,
               "unfinished_build": unfinished, "global_rebuilt": [], "overviews": [],
               "notices": [], "anomalies": [], "pending": []}
    anomalies = summary["anomalies"]

    # 2. Countries
    cols = {c["id"]: c for c in upstream.collections()}
    due = due_countries(cols, state, args.force)
    for iso in sorted(set(state["api"]) - set(cols)):
        anomalies.append(f"{iso}: the STAC API no longer lists this country")
    cap = len(due) if args.max_countries is None else args.max_countries
    todo, later = due[:cap], due[cap:]
    print(f"{len(cols)} API collections, {len(due)} due, {len(todo)} this run", flush=True)
    if args.dry_run:
        mosaics = [y for y in YEARS if changed(state["files"].get(GLOBAL["source"].format(year=y)),
                                               upstream.head(GLOBAL["source"].format(year=y)))]
        print(json.dumps({"due": due, "global_mosaics_changed": mosaics,
                          "unfinished_build": unfinished, "anomalies": anomalies}, indent=1))
        return 0
    # From here on every save of the state says the build is unfinished,
    # until the end of a successful build marks it complete.
    state["build"] = "started"
    changed_lm = set(due_countries(cols, state, False))
    harvested: dict[str, list[dict]] = {}
    duplicates: list[str] = []
    out_of_scope_by_iso: dict[str, list[str]] = {}
    listed_before, usable_before = inventory(state)
    for iso in todo:
        raw_path = args.stac_cache / f"{iso}.json" if args.stac_cache else None
        feats = json.loads(raw_path.read_text()) if raw_path and raw_path.exists() else upstream.items(iso)
        recs = [r for r in (upstream.normalize(f, iso) for f in feats) if r]
        out_of_scope = sorted({f"{f['properties'].get('Release')} {f['properties'].get('project')} "
                               f"{f['properties'].get('resolution')}"
                               for f in feats if upstream.normalize(f, iso) is None})
        out_of_scope_by_iso[iso] = out_of_scope
        keys = [(r["product"], r["year"]) for r in recs]
        dup = sorted({f"{p} {y}" for p, y in keys if keys.count((p, y)) > 1})
        if dup:
            duplicates.append(f"{iso}: several items for {dup}")
        harvested[iso] = recs

    # A listing that drops what the mirror has, or is ambiguous, is not
    # applied on its own: the run stops before changing anything, the
    # workflow opens its failure issue, and a person reruns it with
    # --accept-changes once the change is understood.
    hub = None
    try:
        hub = hub_age_sex_files()
    except Exception as exc:  # noqa: BLE001 - kept as published, tried next run
        print(f"the WorldPop Hub age and sex list could not be read ({exc}); kept as published")
    if hub is not None:
        for year, files in sorted(hub.items()):
            try:
                bands = [band_of(h, year) for h in files]
            except ValueError as exc:
                duplicates.append(f"the Hub lists a misplaced file: {exc}")
                continue
            if len(bands) != len(set(bands)):
                duplicates.append(f"the Hub lists several files for one band in {year}")
    # Two candidates for one item or band cannot be resolved by review
    # alone: the run stops until the code says which one to carry.
    if duplicates:
        write_summary({**summary, "anomalies": duplicates}, False)
        raise SystemExit("upstream lists one item or band twice:\n" + "\n".join(duplicates))
    # The Hub's lists are applied in memory and HEADed now, so the removal
    # check below sees the bands as the server serves them.
    if hub is not None:
        for year in list(state["global"]):
            if year not in hub and state["global"][year].pop("age_sex", None):
                summary["files_changed"] += 1
        for year, files in sorted(hub.items()):
            g = state["global"].setdefault(year, {})
            if g.get("age_sex") != files:
                summary["files_changed"] += 1
            g["age_sex"] = files
    for year, g in sorted(state["global"].items()):
        for href, info in upstream.map_bounded(upstream.head, g.get("age_sex", []), args.workers):
            if changed(state["files"].get(href), info) or href not in state["files"]:
                summary["files_changed"] += 1
                state["files"][href] = info
    recheck = set()
    for iso, recs in harvested.items():
        old = {a["href"] for rec in state["items"].get(iso, []) for a in rec["assets"].values()}
        # The mirror follows the listing (with --accept-changes, removals too).
        state["items"][iso] = sorted(recs, key=lambda r: r["id"])
        c = cols[iso]
        # Recorded so its notice repeats every run (the report job dedupes).
        state["api"][iso] = {"title": c.get("title"), "last_modified": c.get("last_modified"),
                             "out_of_scope": out_of_scope_by_iso[iso]}
        new = {a["href"] for rec in recs for a in rec["assets"].values()}
        # A forced run without a change checks only files it has no record
        # of (all of them with --recheck-files); a changed country rechecks
        # all its files. A seed (--files-cache) trusts its fresh records.
        if args.files_cache:
            recheck |= new - set(state["files"])
        elif args.force and iso not in changed_lm and not args.recheck_files:
            recheck |= new - old
        else:
            recheck |= new
        summary["harvested"].append(iso)
    if len(cols) < 0.9 * len(state["api"]):
        # Most collections missing at once is an API fault, never accepted.
        raise SystemExit(f"the API lists {len(cols)} collections against {len(state['api'])} mirrored")
    for iso in sorted(set(state["api"]) - set(cols)):  # removals, checked below
        state["api"].pop(iso)
        state["items"].pop(iso, None)
        summary["files_changed"] += 1
    state["pending"] = later
    summary["pending"] = later
    for iso, c in sorted(state["api"].items()):
        if c.get("out_of_scope"):
            summary["notices"].append(f"{iso}: the STAC API lists items this mirror does not carry "
                                      f"(release, product, resolution): {c['out_of_scope']}")

    # 3. Files: HEAD what is new or re-harvested, and retry what was missing.
    product = products_of(state)
    sources = {GLOBAL["source"].format(year=y) for y in YEARS}  # checked in step 4
    docs = [RELEASE_STATEMENT, CENSUS_SOURCES]
    missing = {h for h, info in state["files"].items()
               if info.get("status") == 404 and (h in product or h in docs)}
    heads = sorted((recheck | missing | {h for h in product if h not in state["files"]}
                    | {d for d in docs if d not in state["files"]}) - sources)
    print(f"HEAD {len(heads)} files", flush=True)
    for href, info in upstream.map_bounded(upstream.head, heads, args.workers):
        old = state["files"].get(href)
        if changed(old, info) or old is None:
            summary["files_changed"] += 1
            state["files"][href] = info
    budget = int(args.hash_gb * 1e9)
    need = sorted(h for h, cid in product.items()
                  if cid in HASHED and state["files"].get(h, {}).get("size")
                  and state["files"][h].get("status") != 404
                  and not state["files"][h].get("sha256"))
    need += [d for d in docs if state["files"].get(d, {}).get("size")
             and state["files"][d].get("status") != 404 and not state["files"][d].get("sha256")]
    batch, total = [], 0
    for h in need:
        size = state["files"].get(h, {}).get("size", 0)
        if total + size > budget:
            continue
        batch.append(h)
        total += size
    print(f"hash {len(batch)} files ({total / 1e9:.1f} GB); {len(need) - len(batch)} wait", flush=True)
    for href, info in upstream.map_bounded(upstream.fetch, batch, args.workers):
        if info.get("status") == 404:
            summary["files_changed"] += 1
        state["files"][href] = info
        summary["hashed_bytes"] += info.get("size", 0)
    summary["unhashed_backlog"] = len(need) - len(batch)
    listed_after, usable_after = inventory(state)
    anomalies += [f"{x}: no longer listed upstream" for x in sorted(listed_before - listed_after)]
    anomalies += [f"{x}: listed, but none of its files is available any more"
                  for x in sorted((usable_before - usable_after) & listed_after)]
    # A run that would remove something the mirror has (a country, a
    # product-year, a Hub band) stops here, before anything is saved. The
    # workflow opens its failure issue; a person checks the list and reruns
    # with --accept-changes <digest>, which applies exactly that list.
    if args.accept_changes and not anomalies:
        raise SystemExit("--accept-changes was given, but this run sees nothing to accept: the "
                         "reviewed change is not visible now; rerun without it")
    if anomalies and args.accept_changes != digest(anomalies):
        write_summary(summary, False)
        print("\n".join(f"ANOMALY {a}" for a in anomalies))
        raise SystemExit(f"upstream dropped something; review the ANOMALY lines, then rerun "
                         f"with --accept-changes {digest(anomalies)}")

    # 4. Global mosaics, and the Hub's global age and sex files.
    rebuild_years = []
    for year in YEARS:
        href = GLOBAL["source"].format(year=year)
        info = upstream.head(href)
        g = state["global"].setdefault(str(year), {})
        if info.get("status") == 404:
            # The COG stays; its source asset is dropped while the server
            # lacks it, and its record keeps the size and sha256 it had.
            if state["files"].get(href, {}).get("status") != 404:
                summary["files_changed"] += 1
                state["files"][href] = {**state["files"].get(href, {}), "status": 404}
            summary["notices"].append(f"the global mosaic {href} is missing (404); its COG is kept")
        elif changed(state["files"].get(href), info) or not g.get("cog"):
            rebuild_years.append(year)
    if rebuild_years:
        save_state(state)
        subprocess.run([PY, str(Path(__file__).parent / "make_global_cogs.py"), "--force",
                        "--years", *map(str, rebuild_years), *cache], check=True)
        state = load_state()
        summary["global_rebuilt"] = rebuild_years

    # 5. Overviews whose sources (by ETag) differ from the ones they were drawn
    # from, or that are missing. Sources that cannot make one stop the run.
    from make_overview import source_problem, source_versions
    themes = set()
    for t in ("population", "under5", "dug"):
        versions = source_versions(t, state)
        if state["overviews"].get(t, {}).get("sources") == versions:
            continue
        problem = source_problem(t, list(versions))
        if problem:
            save_state(state)
            raise SystemExit(f"the {t} overview cannot be redrawn: {problem}")
        themes.add(t)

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

    # Notices change nothing in the catalog: the workflow's report job posts
    # each one that its review issue does not already hold.
    did_change = bool(summary["harvested"] or summary["files_changed"]
                      or summary["hashed_bytes"] or rebuild_years or themes or unfinished
                      or args.force or state.get("synced") is None)
    if did_change:
        state["synced"] = now()
        lm = [c.get("last_modified") for c in state["api"].values() if c.get("last_modified")]
        state["source_updated"] = (max(lm)[:19] + "Z") if lm else None
        # build is "started" (set above): a rerun rebuilds, and the
        # publishers refuse the state until the end of this block.
        save_state(state)
        for theme in sorted(themes):
            subprocess.run([PY, str(Path(__file__).parent / "make_overview.py"), theme, *cache],
                           check=True)
            summary["overviews"].append(theme)
        state = load_state()
        import build_catalog
        build_catalog.build()
        # An unfinished build may have stopped before its thumbnails: redo
        # those whose overview is on disk (a tree rebuilt from the published
        # state has none for the overviews it did not redraw).
        from build_catalog import OVERVIEW_THEME
        dirs = [str(CATALOG / c) for c, t in OVERVIEW_THEME.items()
                if t in summary["overviews"] or (unfinished and (CATALOG / c / "overview.tif").exists())]
        if dirs:
            subprocess.run([PY, str(Path(__file__).parent / "make_thumbnail.py"), *dirs], check=True)
            build_catalog.build()
        state = load_state()
        state["build"] = "complete"
        save_state(state)
    write_summary(summary, did_change)
    print(json.dumps({k: v for k, v in summary.items() if k != "harvested"}, indent=1))
    print(f"changed={did_change} harvested={len(summary['harvested'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
