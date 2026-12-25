#!/usr/bin/env python3
"""Run every SQL and Python fence in the published docs; fail on an error or
an empty result.

The docs under catalog/ are the only copy of the queries: this reads them
from the Markdown. SQL runs in DuckDB (with httpfs), Python in a subprocess
with this interpreter. A fence preceded by ``<!-- no-rows -->`` may return no
rows, and one preceded by ``<!-- nulls-ok -->`` may return NULLs; any other
NULL in a SQL result fails (a documented asset that is missing). The
country guides share one query shape: with DOCS_BASE every country guide
runs, against the publication only the first of each collection, and each
must return exactly the items of its country. A country guide is built with upstream values, so only its SQL runs,
and only when it matches the generator's template exactly. Python runs with
no cloud credentials in its environment.

    python tests/test_doc_queries.py                     # against the published URLs
    DOCS_BASE=catalog python tests/test_doc_queries.py   # before publishing
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
PUBLIC = "https://data.source.coop/portolan-mirrors/worldpop"
LOCAL = os.environ.get("DOCS_BASE")
FENCE = re.compile(r"(<!-- (?:no-rows|nulls-ok) -->\s*)?```(sql|python)\n(.*?)```", re.S)


def docs() -> list[Path]:
    out = [CATALOG / "README.md", CATALOG / "AGENTS.md"]
    for coll in sorted(CATALOG.glob("*/collection.json")):
        cdir = coll.parent
        out += [cdir / "README.md", cdir / "AGENTS.md"]
        # Every country guide against the local tree; the first one per
        # collection against the publication (each would read the index).
        guides = [c.parent / "AGENTS.md" for c in sorted(cdir.glob("*/catalog.json"))]
        out += guides if LOCAL else guides[:1]
    return [p for p in out if p.exists()]


def country_items(guide: Path) -> set[str] | None:
    cat = guide.parent / "catalog.json"
    if not cat.exists() or guide.parent == CATALOG:
        return None
    return {link["href"].split("/")[1] for link in json.loads(cat.read_text())["links"]
            if link["rel"] == "item"}


def localize(code: str, lang: str) -> str:
    """With DOCS_BASE, the item indexes are read from the local tree (they
    are rebuilt on every run); every other file stays the published one, as
    a tree rebuilt from the published state lacks unchanged COGs."""
    if not LOCAL:
        return code
    local = str((ROOT / LOCAL).resolve())
    return re.sub(re.escape(PUBLIC) + r"(/[^'\"\s]+?\.parquet)",
                  lambda m: (local if lang == "sql" else f"file://{local}") + m.group(1), code)


def run_sql(code: str) -> tuple[list, bool]:
    """The last statement's rows, and whether any statement returned a NULL."""
    con = duckdb.connect()
    con.sql("INSTALL httpfs; LOAD httpfs;")
    statements = [s.strip() for s in code.split(";") if s.strip()
                  and not all(line.strip().startswith("--") for line in s.strip().splitlines())]
    result, nulls = [], False
    for stmt in statements:
        rel = con.sql(stmt)
        if rel is not None:
            result = rel.fetchall()
            nulls |= any(v is None for row in result for v in row)
            print("    " + repr(result[:3])[:300])
    return result, nulls


COUNTRY_SQL = re.compile(
    r'SELECT "worldpop:year" AS year, id, assets\.[A-Za-z0-9_]+\.href AS href\n'
    r"FROM read_parquet\('[^'\n]+/items\.parquet'\)\n"
    r"WHERE \"worldpop:iso3\" = '[A-Z]{3}'\n"
    r"ORDER BY year;\n")


def run_python(code: str) -> int:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("AWS_", "ACTIONS_ID_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"))}
    env.update(AWS_CONFIG_FILE=os.devnull, AWS_SHARED_CREDENTIALS_FILE=os.devnull,
               AWS_NO_SIGN_REQUEST="YES")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                          timeout=900)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip().splitlines()[-1] if proc.stderr else "failed")
    print("    " + proc.stdout.strip()[:300])
    return len(proc.stdout.strip().splitlines())


failures, ran = [], 0
for path in docs():
    text = path.read_text()
    for m in FENCE.finditer(text):
        marker = m.group(1) or ""
        allow_empty, allow_null = "no-rows" in marker, "nulls-ok" in marker
        lang, code = m.group(2), localize(m.group(3), m.group(2))
        where = f"{path.relative_to(ROOT)} ({lang}, line {text[:m.start()].count(chr(10)) + 1})"
        if country_items(path) is not None:
            if lang != "sql" or not COUNTRY_SQL.fullmatch(m.group(3)):
                failures.append(f"{where}: a country guide fence that is not the template query")
                continue
        print(f"run {where}")
        ran += 1
        result, nulls = [], False
        try:
            if lang == "sql":
                result, nulls = run_sql(code)
                rows = len(result)
            else:
                rows = run_python(code)
        except Exception as exc:  # noqa: BLE001 - report every failing fence
            failures.append(f"{where}: {exc}")
            continue
        if rows == 0 and not allow_empty:
            failures.append(f"{where}: returned no rows")
        if lang == "sql" and not allow_null and nulls:
            failures.append(f"{where}: returned a NULL (a missing asset?)")
        expected = country_items(path) if lang == "sql" else None
        if expected is not None and {r[1] for r in result} != expected:
            failures.append(f"{where}: returned {len(result)} items, the folder holds {len(expected)}")

print(f"\n{ran} fence(s) run")
if ran == 0:
    failures.append("no SQL or Python fence found under catalog/")
if failures:
    print("\n".join(f"FAIL {f}" for f in failures))
    sys.exit(1)
print("every documented query ran")
