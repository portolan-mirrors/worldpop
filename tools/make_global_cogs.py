"""Convert WorldPop's global 1 km population mosaics to COGs and record them in the state.

For each year, download WorldPop's mosaic (about 280 MB; the server has no
range reads), check its sha256, and rewrite it with GDAL as a COG: the same
float32 pixels and nodata, DEFLATE (level 9, no predictor: smaller than
the floating-point predictor on these sparse grids), 512 px
tiles and AVERAGE internal overviews. The COG lands at
catalog/global-population-1km/<id>/<id>.tif, which tools/publish.py uploads.
The state records the source file (size, ETag, Last-Modified, sha256) and the
COG (size, sha256, grid, statistics over valid pixels).

    python tools/make_global_cogs.py                  # every year missing a COG
    python tools/make_global_cogs.py --years 2025     # rebuild one year
    python tools/make_global_cogs.py --cache DIR      # reuse downloads in DIR
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upstream  # noqa: E402
from common import CATALOG, GLOBAL, YEARS, load_state, save_state, sha256_file  # noqa: E402


def stats(path: Path) -> dict:
    lo, hi, total, n = np.inf, -np.inf, 0.0, 0
    sq = 0.0
    with rasterio.open(path) as ds:
        for _, win in ds.block_windows(1):
            a = ds.read(1, window=win, masked=True).compressed().astype(np.float64)
            if a.size:
                lo, hi = min(lo, a.min()), max(hi, a.max())
                total += a.sum(); sq += (a * a).sum(); n += a.size
    mean = total / n
    return {"minimum": round(float(lo), 4), "maximum": round(float(hi), 4),
            "mean": round(mean, 4), "stddev": round(float(np.sqrt(sq / n - mean * mean)), 4),
            "valid_percent": None, "sum": round(total)}


def convert(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["gdal_translate", "-q", "-of", "COG", "-co", "COMPRESS=DEFLATE",
                    "-co", "LEVEL=9", "-co", "BLOCKSIZE=512",
                    "-co", "OVERVIEWS=IGNORE_EXISTING", "-co", "RESAMPLING=AVERAGE",
                    "-co", "NUM_THREADS=ALL_CPUS", "-co", "STATISTICS=NO",
                    str(src), str(dst)], check=True)
    from rio_cogeo.cogeo import cog_validate
    ok, errors, _ = cog_validate(str(dst))
    if not ok:
        raise SystemExit(f"{dst}: not a valid COG: {errors}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--years", type=int, nargs="*")
    ap.add_argument("--cache", type=Path, help="folder holding downloaded mosaics (data.worldpop.org paths)")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    state = load_state()
    glob_state = state.setdefault("global", {})
    for year in args.years or YEARS:
        href = GLOBAL["source"].format(year=year)
        name = href.rsplit("/", 1)[1]
        dst = CATALOG / GLOBAL["id"] / name[:-4] / name
        g = glob_state.setdefault(str(year), {})
        if g.get("cog") and dst.exists() and not args.force:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            cached = args.cache / href.split("data.worldpop.org/", 1)[1] if args.cache else None
            if cached and cached.exists():
                src = cached
                info = upstream.head(href)
                info["sha256"] = sha256_file(src)
                if info.get("size") != src.stat().st_size:
                    raise SystemExit(f"{src}: cached copy is not the size the server reports")
            else:
                src = Path(tmp) / name
                info = upstream.fetch(href, dest=src)
            state["files"][href] = info
            convert(src, dst)
        with rasterio.open(dst) as ds:
            t = ds.transform
            grid = {"shape": [ds.height, ds.width], "transform": [t.a, t.b, t.c, t.d, t.e, t.f]}
        g["cog"] = {**grid, "size": dst.stat().st_size, "sha256": sha256_file(dst),
                    "stats": {k: v for k, v in stats(dst).items() if k in
                              ("minimum", "maximum", "mean", "stddev")}}
        save_state(state)
        print(f"{year}: {info['size']:,} -> {g['cog']['size']:,} bytes", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
