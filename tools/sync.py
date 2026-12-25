"""Detect upstream changes and rebuild what changed.

One run:

1. Load the state the published catalog was built from (``--from-published``
   fetches it from the bucket's sync/ folder, as CI does).
2. Read ``/collections`` of the WorldPop STAC API: one request with every
   country's ``last_modified``. A country whose ``last_modified`` moved, or
   that is new, is re-harvested (its items, about 80, in one or two pages).
   Items of another release or an unknown product are left out and reported.
   Nothing is deleted on upstream's word: an item, a country or a Hub band
   that upstream stops listing is kept, marked in the state, and reported
   every run while it is missing. A file the server answers with 404 is
   dropped from its item (its record stays, marked).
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
        out[str(d["popyear"])] = sorted(d["files"])
    return out


def band_of(href: str, year: str) -> str:
    """global_t_00_2025_CN_1km_R2025A_UA_v1.tif -> global_t_00"""
    return href.rsplit("/", 1)[1].split(f"_{year}_")[0]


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
            or state["api"][iso].get("gone")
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
    summary = {"harvested": [], "removed_countries": [], "files_changed": 0, "hashed_bytes": 0,
               "unfinished_build": unfinished,
               "global_rebuilt": [], "overviews": [], "notices": [], "pending": []}

    # 2. Countries
    cols = {c["id"]: c for c in upstream.collections()}
    due = due_countries(cols, state, args.force)
    gone = sorted(set(state["api"]) - set(cols))
    if len(cols) < 0.9 * len(state["api"]):
        # Most collections missing at once is an API fault, not a change.
        raise SystemExit(f"the API lists {len(cols)} collections against {len(state['api'])} "
                         "mirrored; refusing to remove them")
    # Nothing is deleted on upstream's word: a country the API stops listing
    # keeps its records, marked, and is reported every run until it returns
    # (it is then due, as its last_modified no longer matches).
    for iso in gone:
        if not state["api"][iso].get("gone"):
            state["api"][iso].update(gone=True, last_modified=None)
            summary["removed_countries"].append(iso)
    cap = len(due) if args.max_countries is None else args.max_countries
    todo, later = due[:cap], due[cap:]
    print(f"{len(cols)} API collections, {len(due)} due, {len(todo)} this run", flush=True)
    if args.dry_run:
        mosaics = [y for y in YEARS if changed(state["files"].get(GLOBAL["source"].format(year=y)),
                                               upstream.head(GLOBAL["source"].format(year=y)))]
        print(json.dumps({"due": due, "removed": gone, "global_mosaics_changed": mosaics,
                          "unfinished_build": unfinished}, indent=1))
        return 0
    def markers(st: dict) -> str:
        return json.dumps([{i: [c.get("gone"), c.get("unlisted"), c.get("out_of_scope"),
                                c.get("duplicates")] for i, c in st["api"].items()},
                           {y: [g.get("age_sex_unlisted"), g.get("age_sex_duplicates")]
                            for y, g in st["global"].items()}],
                          sort_keys=True)
    markers_before = markers(state)
    recheck = set()
    # From here on every save of the state says the build is unfinished,
    # until the end of a successful build marks it complete.
    state["build"] = "started"
    changed_lm = set(due_countries(cols, state, False))
    replaced: dict[str, list[dict]] = {}
    for iso in todo:
        raw_path = args.stac_cache / f"{iso}.json" if args.stac_cache else None
        feats = json.loads(raw_path.read_text()) if raw_path and raw_path.exists() else upstream.items(iso)
        recs = [r for r in (upstream.normalize(f, iso) for f in feats) if r]
        # What the mirror leaves out is recorded per country, so the notice
        # repeats every run while it holds (the report job dedupes it).
        out_of_scope = sorted({f"{f['properties'].get('Release')} {f['properties'].get('project')} "
                               f"{f['properties'].get('resolution')}"
                               for f in feats if upstream.normalize(f, iso) is None})
        # Two current items for one product and year is an upstream anomaly:
        # the country keeps its mirrored records until it is resolved.
        keys = [(r["product"], r["year"]) for r in recs]
        if len(keys) != len(set(keys)):
            dup = sorted({f"{p} {y}" for p, y in keys if keys.count((p, y)) > 1})
            state["api"].setdefault(iso, {})["duplicates"] = dup
            print(f"{iso}: several items for {dup}; kept as mirrored", flush=True)
            continue
        # An item the API no longer lists is kept, marked, and reported
        # every run while it is missing; one that returns is just updated.
        # Keyed by product and year, so a renamed item replaces the old one
        # (once its files are checked: see "replaced" below).
        new_keys = set(keys)
        kept = [r for r in state["items"].get(iso, []) if (r["product"], r["year"]) not in new_keys]
        replaced[iso] = [r for r in state["items"].get(iso, [])
                         if (r["product"], r["year"]) in new_keys
                         and r["id"] not in {n["id"] for n in recs}]
        old = {a["href"] for rec in state["items"].get(iso, []) for a in rec["assets"].values()}
        state["items"][iso] = sorted(recs + kept, key=lambda r: r["id"])
        c = cols[iso]
        state["api"][iso] = {"title": c.get("title"), "last_modified": c.get("last_modified"),
                             "out_of_scope": out_of_scope,
                             "unlisted": sorted(r["id"] for r in kept)}
        new = {a["href"] for rec in state["items"][iso] for a in rec["assets"].values()}
        # A forced run without a change checks only files it has no record
        # of (all of them with --recheck-files); a changed country rechecks
        # all its files. A seed (--files-cache) trusts its fresh records.
        if args.files_cache or (args.force and iso not in changed_lm and not args.recheck_files):
            recheck |= new - old - set(state["files"])
        else:
            recheck |= new
        summary["harvested"].append(iso)
    state["pending"] = later
    summary["pending"] = later
    # What is kept but no longer listed is rechecked every run, so a file
    # that changes or disappears afterwards is still noticed.
    for iso, c in state["api"].items():
        unlisted = set(c.get("unlisted", []))
        for rec in state["items"].get(iso, []):
            if c.get("gone") or rec["id"] in unlisted:
                recheck |= {a["href"] for a in rec["assets"].values()}
    for iso, c in sorted(state["api"].items()):
        if c.get("out_of_scope"):
            summary["notices"].append(f"{iso}: the STAC API lists items this mirror does not carry "
                                      f"(release, product, resolution): {c['out_of_scope']}")
        if c.get("unlisted"):
            summary["notices"].append(f"{iso}: {len(c['unlisted'])} items the STAC API no longer "
                                      f"lists, kept as mirrored: {c['unlisted']}")
        if c.get("gone"):
            summary["notices"].append(f"{iso}: the STAC API no longer lists this country; "
                                      "kept as mirrored")
        if c.get("duplicates"):
            summary["notices"].append(f"{iso}: the STAC API lists several items for {c['duplicates']}; "
                                      "the country is kept as mirrored")

    # 3. Files: HEAD what is new or re-harvested, then hash within the budget.
    product = products_of(state)
    docs = [RELEASE_STATEMENT, CENSUS_SOURCES]
    # A file last seen missing (404) is retried every run.
    missing = {h for h, info in state["files"].items() if info.get("status") == 404}
    heads = sorted((recheck | missing | {h for h in product if h not in state["files"]}
                    | {d for d in docs if d not in state["files"]}))
    print(f"HEAD {len(heads)} files", flush=True)
    for href, info in upstream.map_bounded(upstream.head, heads, args.workers):
        old = state["files"].get(href)
        if changed(old, info) or old is None:
            summary["files_changed"] += 1
            state["files"][href] = info
    # A renamed item replaces its predecessor only if one of its files is
    # there; otherwise the predecessor stays, marked unlisted.
    def usable(h: str) -> bool:
        info = state["files"].get(h) or {}
        return bool(info.get("size")) and info.get("status") != 404
    for iso, olds in replaced.items():
        for old_rec in olds:
            key = (old_rec["product"], old_rec["year"])
            cur = next(r for r in state["items"][iso] if (r["product"], r["year"]) == key)
            if not any(usable(a["href"]) for a in cur["assets"].values()) \
                    and any(usable(a["href"]) for a in old_rec["assets"].values()):
                state["items"][iso] = sorted([r for r in state["items"][iso] if r is not cur]
                                             + [old_rec], key=lambda r: r["id"])
                state["api"][iso]["unlisted"] = sorted(state["api"][iso]["unlisted"] + [old_rec["id"]])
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

    # 4. Global mosaics. One that is gone upstream keeps its COG, reported.
    rebuild_years = []
    for year in YEARS:
        href = GLOBAL["source"].format(year=year)
        info = upstream.head(href)
        g = state["global"].setdefault(str(year), {})
        if info.get("status") == 404:
            # The COG this mirror made stays and its source asset is dropped;
            # the source's record (size, sha256) is kept, marked missing.
            if state["files"].get(href, {}).get("status") != 404:
                summary["files_changed"] += 1
            state["files"][href] = {**state["files"].get(href, {}), "status": 404}
            summary["notices"].append(f"the global mosaic {href} is gone (404); its COG is kept")
        elif changed(state["files"].get(href), info) or not g.get("cog"):
            rebuild_years.append(year)
    # The Hub's global age and sex lists, merged by band: a band's new URL
    # replaces its old one; a band or year the Hub drops is kept, marked, and
    # reported every run while it is missing. Every kept file is HEADed.
    try:
        hub = hub_age_sex_files()
    except Exception as exc:  # noqa: BLE001 - kept as published, tried next run
        hub = None
        print(f"the WorldPop Hub age and sex list could not be read ({exc}); kept as published")
    if hub is not None:
        for year in sorted(set(hub) | {y for y, g in state["global"].items() if g.get("age_sex")}):
            g = state["global"].setdefault(year, {})
            old = {band_of(h, year): h for h in g.get("age_sex", [])}
            bands = [band_of(h, year) for h in hub.get(year, [])]
            if len(bands) != len(set(bands)):
                g["age_sex_duplicates"] = sorted({b for b in bands if bands.count(b) > 1})
                continue  # an upstream anomaly: the year stays as mirrored
            g.pop("age_sex_duplicates", None)
            new = {band_of(h, year): h for h in hub.get(year, [])}
            g["age_sex_unlisted"] = sorted(set(old) - set(new))
            merged = sorted({**old, **new}.values())
            if merged != g.get("age_sex"):
                summary["files_changed"] += 1
            g["age_sex"] = merged
    for year, g in sorted(state["global"].items()):
        if g.get("age_sex_duplicates"):
            summary["notices"].append(f"the Hub lists several files for the {year} bands "
                                      f"{g['age_sex_duplicates']}; the year is kept as mirrored")
        if g.get("age_sex_unlisted"):
            summary["notices"].append(f"the Hub no longer lists the global age and sex bands "
                                      f"{g['age_sex_unlisted']} of {year}; kept as mirrored")
        for href, info in upstream.map_bounded(upstream.head, g.get("age_sex", []), args.workers):
            if changed(state["files"].get(href), info) or href not in state["files"]:
                summary["files_changed"] += 1
                state["files"][href] = {**state["files"].get(href, {}), **info} \
                    if info.get("status") == 404 else info
    if rebuild_years:
        save_state(state)
        subprocess.run([PY, str(Path(__file__).parent / "make_global_cogs.py"), "--force",
                        "--years", *map(str, rebuild_years), *cache], check=True)
        state = load_state()
        summary["global_rebuilt"] = rebuild_years

    # 5. Overviews whose sources (by ETag) differ from the ones they were drawn
    # from, or that are missing.
    from make_overview import source_problem, source_versions
    themes = set()
    for t in ("population", "under5", "dug"):
        sources = source_versions(t, state)
        if state["overviews"].get(t, {}).get("sources") == sources:
            continue
        problem = source_problem(t, list(sources))
        if problem:
            summary["notices"].append(f"the {t} overview was not redrawn ({problem}); "
                                      "the published one is kept")
            continue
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
    did_change = bool(markers(state) != markers_before or summary["harvested"]
                      or summary["removed_countries"] or summary["files_changed"]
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
