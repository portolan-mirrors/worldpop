"""Build one of the three global overview COGs and record it in the state.

Themes:

- ``population``: WorldPop's 2025 global population mosaic (1 km), binned
  into build_catalog.POP_BINS. Copied into population-100m, population-1km
  and global-population-1km.
- ``under5``: the sum of the 2025 global mosaics for total ages 0-12 months
  and 1-4 years, binned into U5_BINS. Copied into the three age and sex
  collections.
- ``dug``: every country's 2025 GRID L2 raster, mosaicked and reprojected
  from Mollweide to EPSG:4326 with nearest-neighbour, coloured per class.

Each is written as 8-bit RGBA on WorldPop's 1/120 degree grid (alpha 0 where
the source has no data), as a DEFLATE COG with nearest-neighbour overviews.
The sources are downloaded whole (the server has no range reads); pass
``--cache`` to reuse a folder of downloads laid out as data.worldpop.org.

    python tools/make_overview.py population [--cache DIR]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upstream  # noqa: E402
from build_catalog import DUG_L2, OVERVIEW_THEME, POP_BINS, U5_BINS  # noqa: E402
from common import CATALOG, GLOBAL, load_state, save_state, sha256_file  # noqa: E402

RES = 1 / 120
WIDTH, HEIGHT = 43200, 17280
TRANSFORM = from_origin(-180, 84, RES, RES)
STRIP = 1024


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def local(href: str, cache: Path | None, tmp: Path, etag: str | None) -> Path:
    """The source bytes: a cached copy of the version in the state, else a download."""
    p, _ = upstream.cached(href, cache, etag)
    if p is not None:
        return p
    p = tmp / href.rsplit("/", 1)[1]
    upstream.fetch(href, dest=p)
    return p


def binned_rgba(values: np.ma.MaskedArray, bins) -> np.ndarray:
    rgba = np.zeros((4,) + values.shape, np.uint8)
    data = values.filled(np.nan)
    for lo, hi, colour in bins:
        sel = data >= lo if hi is None else (data >= lo) & (data < hi)
        for i, c in enumerate(hexrgb(colour)):
            rgba[i][sel] = c
        rgba[3][sel] = 255
    return rgba


def write_rgba(out_tif: Path, strips) -> None:
    prof = {"driver": "GTiff", "width": WIDTH, "height": HEIGHT, "count": 4, "dtype": "uint8",
            "crs": "EPSG:4326", "transform": TRANSFORM, "tiled": True, "blockxsize": 512,
            "blockysize": 512, "compress": "deflate", "photometric": "RGB", "BIGTIFF": "IF_SAFER"}
    raw = out_tif.with_suffix(".raw.tif")
    with rasterio.open(raw, "w", **prof) as dst:
        from rasterio.enums import ColorInterp
        dst.colorinterp = [ColorInterp.red, ColorInterp.green, ColorInterp.blue, ColorInterp.alpha]
        for row, rgba in strips:
            dst.write(rgba, window=((row, row + rgba.shape[1]), (0, WIDTH)))
    subprocess.run(["gdal_translate", "-q", "-of", "COG", "-co", "COMPRESS=DEFLATE",
                    "-co", "LEVEL=9", "-co", "BLOCKSIZE=512", "-co", "RESAMPLING=NEAREST",
                    "-co", "OVERVIEWS=IGNORE_EXISTING", "-co", "NUM_THREADS=ALL_CPUS",
                    "-co", "STATISTICS=YES", str(raw), str(out_tif)], check=True)
    raw.unlink()


def strips_from(paths: list[Path], bins):
    srcs = [rasterio.open(p) for p in paths]
    for s in srcs:
        if (s.width, s.height) != (WIDTH, HEIGHT) or abs(s.transform.c + 180) > 1e-6:
            raise SystemExit(f"{s.name}: not on the expected global 1 km grid")
    for row in range(0, HEIGHT, STRIP):
        h = min(STRIP, HEIGHT - row)
        win = ((row, row + h), (0, WIDTH))
        total = None
        for s in srcs:
            a = s.read(1, window=win, masked=True).astype(np.float32)
            total = a if total is None else total + a
        yield row, binned_rgba(total, bins)


def dug_strips(paths: list[Path], tmp: Path):
    vrt = tmp / "dug.vrt"
    lst = tmp / "dug.txt"
    lst.write_text("\n".join(map(str, paths)))
    subprocess.run(["gdalbuildvrt", "-q", "-srcnodata", "0", "-vrtnodata", "0",
                    "-input_file_list", str(lst), str(vrt)], check=True)
    warped = tmp / "dug4326.tif"
    subprocess.run(["gdalwarp", "-q", "-overwrite", "-t_srs", "EPSG:4326", "-te", "-180", "-60",
                    "180", "84", "-ts", str(WIDTH), str(HEIGHT), "-r", "near", "-srcnodata", "0",
                    "-dstnodata", "0", "-co", "TILED=YES", "-co", "COMPRESS=DEFLATE",
                    "-wo", "NUM_THREADS=ALL_CPUS", "-multi", str(vrt), str(warped)], check=True)
    lut = np.zeros((256, 4), np.uint8)
    for code, _n, _t, colour in DUG_L2:
        lut[code, :3] = hexrgb(colour)
        lut[code, 3] = 255
    with rasterio.open(warped) as s:
        for row in range(0, HEIGHT, STRIP):
            h = min(STRIP, HEIGHT - row)
            a = s.read(1, window=((row, row + h), (0, WIDTH)))
            yield row, np.moveaxis(lut[a], -1, 0)


def source_problem(theme: str, hrefs: list[str]) -> str | None:
    """Why these sources cannot make the theme's overview, or None."""
    if theme == "population" and len(hrefs) != 1:
        return f"{len(hrefs)} available 2025 global mosaics, not 1"
    if theme == "under5":
        for band in ("t_00", "t_01"):
            n = sum(f"/global_{band}_" in h for h in hrefs)
            if n != 1:
                return f"{n} available 2025 global {band} files, not 1"
    if theme == "dug" and not hrefs:
        return "no available 2025 GRID level 2 file"
    return None


def theme_sources(theme: str, state: dict) -> list[str]:
    """The upstream files an overview theme is drawn from (2025 inputs that
    the server has: a file answered with 404 is left out)."""
    if theme == "population":
        hrefs = [GLOBAL["source"].format(year=2025)]
    elif theme == "under5":
        hrefs = [h for h in state["global"].get("2025", {}).get("age_sex", [])
                 if "/global_t_00_" in h or "/global_t_01_" in h]
    else:
        hrefs = sorted(rec["assets"]["grid_l2"]["href"] for recs in state["items"].values()
                       for rec in recs if rec["product"] == "degree-of-urbanisation"
                       and rec["year"] == 2025 and "grid_l2" in rec["assets"])
    return [h for h in hrefs if state["files"].get(h, {}).get("size")
            and state["files"][h].get("status") != 404]


def source_versions(theme: str, state: dict) -> dict[str, str | None]:
    """href -> ETag of each source: an overview is current while this matches."""
    return {h: state["files"].get(h, {}).get("etag") for h in theme_sources(theme, state)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("theme", choices=["population", "under5", "dug"])
    ap.add_argument("--cache", type=Path)
    args = ap.parse_args()
    state = load_state()
    targets = [c for c, t in OVERVIEW_THEME.items() if t == args.theme]
    with tempfile.TemporaryDirectory(dir=str(CATALOG.parent / "work")) as tmpdir:
        tmp = Path(tmpdir)
        hrefs = theme_sources(args.theme, state)
        problem = source_problem(args.theme, hrefs)
        if problem:
            raise SystemExit(f"{args.theme}: {problem}")
        if args.theme == "population":
            strips = strips_from([local(h, args.cache, tmp, state["files"].get(h, {}).get("etag")) for h in hrefs], POP_BINS)
        elif args.theme == "under5":
            strips = strips_from([local(h, args.cache, tmp, state["files"].get(h, {}).get("etag")) for h in hrefs], U5_BINS)
        else:
            paths = list(upstream.map_bounded(lambda h: local(h, args.cache, tmp, state["files"].get(h, {}).get("etag")), hrefs, 3))
            strips = dug_strips([p for _h, p in paths], tmp)
        out = tmp / "overview.tif"
        write_rgba(out, strips)
        from rio_cogeo.cogeo import cog_validate
        if not cog_validate(str(out))[0]:
            raise SystemExit("overview is not a valid COG")
        for cid in targets:
            dst = CATALOG / cid / "overview.tif"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(out.read_bytes())
        t = TRANSFORM
        state["overviews"][args.theme] = {
            "size": out.stat().st_size, "sha256": sha256_file(out), "shape": [HEIGHT, WIDTH],
            "transform": [t.a, t.b, t.c, t.d, t.e, t.f],
            "sources": source_versions(args.theme, state)}
    save_state(state)
    print(f"{args.theme}: {state['overviews'][args.theme]['size']:,} bytes -> {', '.join(targets)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
