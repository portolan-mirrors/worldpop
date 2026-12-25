"""Build the catalog tree under catalog/ from the sync state.

The state (work/state/state.json.gz, published at sync/state.json.gz) holds
every upstream STAC item this catalog uses, normalized by upstream.normalize,
plus the size, ETag, Last-Modified and (where hashed) sha256 of every file
those items link. This script turns it into STAC: the root catalog, one
collection per product, one subcatalog per country inside each country-based
collection, one item per country and year, each collection's items.parquet
(stac-geoparquet), and the READMEs and agent guides (from tools/docs.py).

Tracked in git: catalog.json, each collection.json, README.md, AGENTS.md,
styles/ and thumbnail.png. Generated and published but git-ignored: the
country subcatalogs, item JSON, items.parquet, the overview COGs and the
global mosaic COGs.

    python tools/build_catalog.py                    # from work/state
    python tools/build_catalog.py --from-published   # fetch sync/ state first
"""
from __future__ import annotations

import argparse
import shutil
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs  # noqa: E402
from docs import ITEM_ASSET_TITLES  # noqa: E402
from common import (API, CATALOG, CENSUS_SOURCES, CONTACT, GLOBAL, HOSTING,  # noqa: E402
                    LICENSE_URL, PORTOLAN_SCHEMA, PRODUCTS, PUBLIC, RELEASE_STATEMENT,
                    REPO, STATE_FILE, YEARS, load_state, multihash, sha256_file, write_json)

AGE_SEX_GLOBAL = "age-sex-global-1km"
GLOBAL_ID = GLOBAL["id"]
COLLECTIONS = [*PRODUCTS, GLOBAL_ID, AGE_SEX_GLOBAL]
COUNTRY_COLLECTIONS = list(PRODUCTS)

EXT = {
    "file": "https://stac-extensions.github.io/file/v2.1.0/schema.json",
    "proj": "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "raster": "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
    "sci": "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
    "item_assets": "https://stac-extensions.github.io/item-assets/v1.0.0/schema.json",
    "contacts": "https://stac-extensions.github.io/contacts/v1.0.0/schema.json",
    "classification": "https://stac-extensions.github.io/classification/v2.0.0/schema.json",
    "render": "https://stac-extensions.github.io/render/v2.0.0/schema.json",
}
GEOTIFF = "image/tiff; application=geotiff"
COG = "image/tiff; application=geotiff; profile=cloud-optimized"
OVERVIEW_THEME = {"population-100m": "population", "population-1km": "population",
                  GLOBAL_ID: "population", "age-sex-100m": "under5", "age-sex-1km": "under5",
                  AGE_SEX_GLOBAL: "under5", "degree-of-urbanisation": "dug"}
GLOBAL_EXTENT = [-180.0, -60.0, 180.0, 84.0]

# GHS-DUG grid classes as WorldPop's item descriptions name them (L1: 1, 2, 3;
# L2: 10-30). Names from the GHSL Degree of Urbanisation stage I classes; see
# docs.DUG_SOURCE for the citation and the caveat.
DUG_L2 = [(30, "urban_centre", "Urban centre", "E31A1C"),
          (23, "dense_urban_cluster", "Dense urban cluster", "A6400B"),
          (22, "semi_dense_urban_cluster", "Semi-dense urban cluster", "D9A441"),
          (21, "suburban_or_peri_urban", "Suburban or peri-urban", "FFEE58"),
          (13, "rural_cluster", "Rural cluster", "3B6E2E"),
          (12, "low_density_rural", "Low density rural", "A1C76A"),
          (11, "very_low_density_rural", "Very low density rural", "D7EBB0"),
          (10, "water", "Water", "8EC2EE")]
DUG_L1 = [(3, "urban_centre", "Urban centre"), (2, "urban_cluster", "Urban cluster"),
          (1, "rural", "Rural grid cell")]

# Population overview legend: people per 1 km cell (the 2025 global mosaic).
POP_BINS = [(0, 1, "#F3F0F7"), (1, 10, "#FDE7A9"), (10, 50, "#FDB863"),
            (50, 250, "#F07C4A"), (250, 1000, "#C8395A"), (1000, 5000, "#7A1F78"),
            (5000, None, "#2D0A4A")]
U5_BINS = [(0, 0.2, "#EFF7F4"), (0.2, 2, "#C7E9C0"), (2, 10, "#7FCDBB"),
           (10, 40, "#41B6C4"), (40, 150, "#2C7FB8"), (150, 600, "#253494"),
           (600, None, "#081D58")]


# Render of the population COG items. The render extension's colormap is a
# value-to-colour object, so the overview's legend bins (POP_BINS, intervals)
# cannot be carried over; a linear viridis is the nearest a client can draw.
# Counts are skewed: the ramp saturates at 1,000 people per cell (a ceiling
# that still separates the towns of rural France and the villages of the
# Ganges plain), and starts at -333 so that an empty (0) cell is a quarter
# up the ramp, not the darkest colour.
POP_RENDER = {"people": {"title": "People per 1 km cell, viridis, saturating at 1,000",
                         "assets": ["data"], "colormap_name": "viridis",
                         "rescale": [[-333, 1000]], "nodata": -99999}}


# ------------------------------------------------------------------ helpers

def browser(rel_json: str) -> str:
    return f"https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/{rel_json}"


def nav_links(rel_json: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(rel_json), "type": "text/html",
         "title": "Open in the data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": f"{REPO}/issues", "type": "text/html",
         "title": "Report a problem"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting repository on Source Cooperative"},
    ]


def doc_links(kind: str) -> list[dict]:
    return [{"rel": "describedby", "href": "./README.md", "type": "text/markdown",
             "title": f"{kind} README"},
            {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown",
             "title": f"{kind} agent guide"}]


def dump(path: Path, data: dict) -> None:
    write_json(path, data)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n")


def file_fields(info: dict | None) -> dict:
    out = {}
    if info and info.get("size"):
        out["file:size"] = info["size"]
    if info and info.get("sha256"):
        out["file:checksum"] = multihash(info["sha256"])
    return out


def union_bbox(boxes: list[list[float]]) -> list[float]:
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def bbox_polygon(b: list[float]) -> dict:
    return {"type": "Polygon", "coordinates": [[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]],
                                                [b[0], b[3]], [b[0], b[1]]]]}


def absolute_links(item: dict, rel_path: str) -> dict:
    base = f"{PUBLIC}/{rel_path}"
    row = dict(item)
    row["links"] = [{"rel": "self", "href": base, "type": "application/geo+json"}] + [
        dict(link, href=urllib.parse.urljoin(base, link["href"])) for link in item["links"]]
    row["assets"] = {k: dict(a, href=urllib.parse.urljoin(base, a["href"]))
                     for k, a in item["assets"].items()}
    return row


def providers(cid: str) -> list[dict]:
    return [
        {"name": "WorldPop, University of Southampton", "roles": ["producer", "licensor"],
         "url": "https://www.worldpop.org",
         "description": "Produced the R2025A Global2 demographic data and publishes it on "
                        "data.worldpop.org and in its STAC API."},
        {"name": "Portolan Mirrors", "roles": ["host"], "url": HOSTING, "email": CONTACT,
         "description": ("Maintains this mirror's STAC, item index, overviews and docs"
                         + (", and hosts the COG copies of the global mosaics."
                            if cid == GLOBAL_ID else ". The rasters stay on data.worldpop.org."))},
    ]


def contacts() -> list[dict]:
    return [{"name": "Portolan Mirrors", "organization": "Portolan Mirrors",
             "roles": ["maintainer"], "emails": [{"value": CONTACT}]}]


# --------------------------------------------------------------------- items

def asset_title(cid: str, key: str, a: dict) -> str:
    """Titles from the release statement's naming key, not the API's labels.

    The API titles age group 01 "1-5 years"; the release statement defines it
    as 1 to 4 years. Only the age and sex bands are renamed.
    """
    if cid.startswith("age-sex") and "_" in key and key.split("_")[0] in ("male", "female", "total"):
        sex, age = key.split("_", 1)
        if age in ("female", "male"):
            return f"Total {age}s, all ages"
        return f"{sex.capitalize()}, {age_label(age)}"
    if key == "archive":
        return "All bands of this item in one ZIP"
    return ITEM_ASSET_TITLES.get(key) or a.get("title") or key


def asset_description(cid: str, key: str, rec: dict) -> str:
    where = f"{rec['country']}, {rec['year']}"
    if key == "archive":
        return f"WorldPop's ZIP of every age and sex band of this item ({where})."
    if cid.startswith("age-sex"):
        return (f"Estimated number of people in this sex and age group per cell, {where} "
                "(WorldPop R2025A, constrained).")
    return f"Estimated number of people per cell, {where} (WorldPop R2025A, constrained)."


def usable(info: dict | None) -> bool:
    """A file the server had at the last check."""
    return bool(info) and info.get("status") != 404 and bool(info.get("size"))


def asset_for(cid: str, rec: dict, key: str, a: dict, files: dict) -> dict | None:
    info = files.get(a["href"])
    if not usable(info):
        return None
    is_zip = a["href"].endswith(".zip")
    # WorldPop's GeoTIFFs are the data, and upstream originals that are not
    # COGs: "source" exempts them from the cloud-native format rules
    # (PORTO-FMT-045), "data" keeps them the item's primary assets.
    out = {"href": a["href"], "type": "application/zip" if is_zip else GEOTIFF,
           "roles": ["archive", "source"] if key == "archive" else (
               ["metadata"] if key == "statistics" else ["data", "source"]),
           "title": asset_title(cid, key, a)}
    # The API describes the count rasters as "population density"; they are
    # counts per cell, so only the Degree of Urbanisation keeps its text.
    out["description"] = (a.get("description") if cid == "degree-of-urbanisation"
                          and a.get("description") else asset_description(cid, key, rec))
    out.update(file_fields(info))
    if not is_zip:
        if cid == "degree-of-urbanisation":
            out["data_type"] = "uint8"
            out["nodata"] = 0
            classes = DUG_L1 if key == "grid_l1" else DUG_L2
            out["classification:classes"] = [
                {"value": c[0], "name": c[1], "title": c[2]} for c in classes]
        else:
            out["data_type"] = rec.get("data_type") or "float32"
            if rec.get("nodata") is not None:
                out["nodata"] = rec["nodata"]
            out["unit"] = "people per cell"
            if key == "data" and rec.get("stats"):
                out["statistics"] = rec["stats"]
    return out


def item_for(cid: str, rec: dict, files: dict) -> tuple[dict, list[str]]:
    assets, dropped = {}, []
    for key, a in rec["assets"].items():
        asset = asset_for(cid, rec, key, a, files)
        if asset is None:
            dropped.append(a["href"])
        else:
            assets[key] = asset
    props = {
        "datetime": rec["datetime"],
        "title": rec["title"],
        "worldpop:iso3": rec["iso3"],
        "worldpop:country": rec["country"],
        "worldpop:year": rec["year"],
        "worldpop:release": rec["release"],
        "worldpop:version": rec["version"],
    }
    if rec.get("doi"):
        props["sci:doi"] = rec["doi"]
    if rec.get("citation"):
        props["sci:citation"] = rec["citation"]
    if rec.get("grid"):
        props.update({"proj:code": rec["grid"]["code"], "proj:shape": rec["grid"]["shape"],
                      "proj:transform": rec["grid"]["transform"]})
    exts = [EXT["file"], EXT["proj"], EXT["sci"]]
    if cid == "degree-of-urbanisation":
        exts.append(EXT["classification"])
    iso = rec["iso3"]
    links = [
        {"rel": "root", "href": "../../../catalog.json", "type": "application/json",
         "title": "WorldPop R2025A"},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json",
         "title": f"{rec['country']} ({iso})"},
        {"rel": "collection", "href": "../../collection.json", "type": "application/json",
         "title": PRODUCTS[cid]["title"]},
        {"rel": "via", "href": f"{API}/collections/{iso}/items/{rec['id']}",
         "type": "application/geo+json", "title": "This item in the WorldPop STAC API"},
        {"rel": "license", "href": LICENSE_URL, "type": "text/html", "title": "CC BY 4.0"},
    ]
    if rec.get("doi"):
        links.append({"rel": "cite-as", "href": f"https://doi.org/{rec['doi']}",
                      "type": "text/html", "title": f"DOI {rec['doi']}"})
    return {"type": "Feature", "stac_version": "1.1.0", "stac_extensions": exts,
            "id": rec["id"], "bbox": rec["bbox"], "geometry": rec["geometry"],
            "collection": cid, "properties": props, "links": links, "assets": assets}, dropped


def global_item(year: int, g: dict, files: dict) -> dict:
    src = GLOBAL["source"].format(year=year)
    name = src.rsplit("/", 1)[1]
    iid = name[:-4]
    cog = g["cog"]
    data = {"href": f"./{name}", "type": COG, "roles": ["data"],
            "title": f"Population count, {year}, 1 km (COG copy hosted by this mirror)",
            "description": "WorldPop's global mosaic rewritten as a cloud-optimized GeoTIFF: "
                           "same pixels, DEFLATE compression, 512 px "
                           "tiles and averaged internal overviews. Built by "
                           "tools/make_global_cogs.py.",
            "file:size": cog["size"], "file:checksum": multihash(cog["sha256"]),
            "data_type": "float32", "nodata": -99999, "unit": "people per cell",
            "proj:code": "EPSG:4326", "proj:shape": cog["shape"],
            "proj:transform": cog["transform"]}
    if cog.get("stats"):
        data["statistics"] = cog["stats"]
    source = {"href": src, "type": GEOTIFF, "roles": ["source"],
              "title": f"WorldPop's original global mosaic, {year} (GeoTIFF on data.worldpop.org)",
              "description": "The file this item's COG was made from: a tiled LZW GeoTIFF without "
                             "overviews, served without range reads.",
              **file_fields(files.get(src))}
    b = GLOBAL_EXTENT
    return {"type": "Feature", "stac_version": "1.1.0",
            "stac_extensions": [EXT["file"], EXT["proj"], EXT["sci"], EXT["render"]],
            "id": iid, "bbox": b, "geometry": bbox_polygon(b), "collection": GLOBAL_ID,
            "properties": {"datetime": f"{year}-01-01T00:00:00Z",
                           "title": f"Global population count, {year}, 1 km",
                           "worldpop:year": year, "worldpop:release": "R2025A",
                           "worldpop:version": "v1", "sci:doi": GLOBAL["doi"],
                           "renders": POP_RENDER},
            "links": [
                {"rel": "root", "href": "../../catalog.json", "type": "application/json",
                 "title": "WorldPop R2025A"},
                {"rel": "parent", "href": "../collection.json", "type": "application/json",
                 "title": GLOBAL["title"]},
                {"rel": "collection", "href": "../collection.json", "type": "application/json",
                 "title": GLOBAL["title"]},
                {"rel": "license", "href": LICENSE_URL, "type": "text/html",
                 "title": "CC BY 4.0"},
                {"rel": "cite-as", "href": f"https://doi.org/{GLOBAL['doi']}",
                 "type": "text/html", "title": f"DOI {GLOBAL['doi']}"},
            ],
            # A source the server no longer has is not advertised.
            "assets": {"data": data, **({"source": source} if usable(files.get(src)) else {})}}


AGE_LABEL = {"00": "0 to 12 months", "01": "1 to 4 years", "90": "90 years and over"}
SEX = {"m": "male", "f": "female", "t": "total"}


def age_label(age: str) -> str:
    return AGE_LABEL.get(age) or f"{int(age)} to {int(age) + 4} years"


def agesex_global_item(year: int, hrefs: list[str], files: dict, grid: dict) -> tuple[dict, list]:
    assets, dropped = {}, []
    for h in sorted(hrefs):
        name = h.rsplit("/", 1)[1]           # global_t_00_2025_CN_1km_R2025A_UA_v1.tif
        sex, age = name.split("_")[1:3]
        key = f"{SEX[sex]}_{age}"
        info = files.get(h)
        if not usable(info):
            dropped.append(h)
            continue
        assets[key] = {"href": h, "type": GEOTIFF, "roles": ["data", "source"],
                       "title": f"{SEX[sex].capitalize()}, {age_label(age)}",
                       "description": f"Estimated number of {SEX[sex] + ' ' if sex != 't' else ''}"
                                      f"people aged {age_label(age)} per 1 km cell, worldwide, "
                                      f"{year} (WorldPop R2025A global mosaic).",
                       "data_type": "float32", "nodata": -99999, "unit": "people per cell",
                       **file_fields(info)}
    b = GLOBAL_EXTENT
    iid = f"global_agesex_{year}_CN_1km_R2025A_UA_v1"
    props = {"datetime": f"{year}-01-01T00:00:00Z",
             "title": f"Global age and sex structures, {year}, 1 km",
             "worldpop:year": year, "worldpop:release": "R2025A", "worldpop:version": "v1",
             "sci:doi": "10.5258/SOTON/WP00846"}
    if grid:
        props.update({"proj:code": "EPSG:4326", "proj:shape": grid["shape"],
                      "proj:transform": grid["transform"]})
    return {"type": "Feature", "stac_version": "1.1.0",
            "stac_extensions": [EXT["file"], EXT["proj"], EXT["sci"]],
            "id": iid, "bbox": b, "geometry": bbox_polygon(b), "collection": AGE_SEX_GLOBAL,
            "properties": props,
            "links": [
                {"rel": "root", "href": "../../catalog.json", "type": "application/json",
                 "title": "WorldPop R2025A"},
                {"rel": "parent", "href": "../collection.json", "type": "application/json",
                 "title": docs.AGE_SEX_GLOBAL_TITLE},
                {"rel": "collection", "href": "../collection.json", "type": "application/json",
                 "title": docs.AGE_SEX_GLOBAL_TITLE},
                {"rel": "license", "href": LICENSE_URL, "type": "text/html",
                 "title": "CC BY 4.0"},
                {"rel": "cite-as", "href": "https://doi.org/10.5258/SOTON/WP00846",
                 "type": "text/html", "title": "DOI 10.5258/SOTON/WP00846"},
            ], "assets": assets}, dropped


# ------------------------------------------------------------- collections

def overview_asset(cid: str, state: dict) -> dict | None:
    ov = state.get("overviews", {}).get(OVERVIEW_THEME[cid])
    if not ov:
        return None
    return {"href": "./overview.tif", "type": COG, "roles": ["overview", "visual"],
            "title": docs.OVERVIEW_TITLE[OVERVIEW_THEME[cid]],
            "description": docs.overview_description(cid, OVERVIEW_THEME[cid]),
            "file:size": ov["size"], "file:checksum": multihash(ov["sha256"]),
            "datetime": "2025-01-01T00:00:00Z", "proj:code": "EPSG:4326",
            "proj:shape": ov["shape"], "proj:transform": ov["transform"],
            "data_type": "uint8",
            "bands": [{"name": n, "description": d} for n, d in (
                ("red", "Red of the legend colour"), ("green", "Green of the legend colour"),
                ("blue", "Blue of the legend colour"),
                ("alpha", "255 where the source has a value, 0 where it has no data"))]}


def doc_asset(key: str, state: dict) -> dict | None:
    href, title, typ, desc = {
        "release-statement": (RELEASE_STATEMENT, "R2025A release statement (WorldPop, PDF)",
                              "application/pdf",
                              "How the Global2 R2025A data were made, the file naming key, "
                              "limitations and use recommendations."),
        "census-sources": (CENSUS_SOURCES, "Census input sources per country (WorldPop, XLSX)",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           "The census and projection inputs WorldPop used for each country."),
    }[key]
    info = state["files"].get(href)
    if not usable(info):
        return None
    return {"href": href, "type": typ, "roles": ["metadata"], "title": title,
            "description": desc, **file_fields(info)}


SEX_TOTALS = {"total_female", "total_male"}


def item_assets(cid: str, sample_items: list[dict]) -> dict:
    out = {}
    for it in sample_items:
        for k, a in it["assets"].items():
            if k in out:
                continue
            d = {f: a[f] for f in ("type", "roles", "data_type", "nodata", "unit",
                                   "classification:classes") if f in a}
            t = a.get("title") or k
            # Drop the country and year from upstream titles ("Male 0-1 years - Rwanda 2025").
            d["title"] = t.split(" - ")[0] if " - " in t else docs.ITEM_ASSET_TITLES.get(k, t)
            out[k] = d
    return dict(sorted(out.items()))


def collection_for(cid: str, state: dict, items: list[dict], countries: list[tuple],
                   cdir: Path) -> dict:
    meta = docs.collection_meta(cid)
    bbox = union_bbox([it["bbox"] for it in items]) if items else GLOBAL_EXTENT
    years = sorted({it["properties"]["worldpop:year"] for it in items})
    assets = {
        "items": {"href": "./items.parquet", "type": "application/vnd.apache.parquet",
                  "roles": ["collection-mirror"], "title": "Item index (stac-geoparquet)",
                  "description": "Every item of this collection, one row per "
                                 + ("country and year" if cid in PRODUCTS else "year")
                                 + ". Query this rather than crawling the item JSON."},
    }
    ov = overview_asset(cid, state)
    if ov:
        assets["overview"] = ov
    assets["style"] = {"href": "./styles/default.json", "type": "application/vnd.mapbox.style+json",
                       "roles": ["style", "default"], "title": docs.STYLE_TITLE[OVERVIEW_THEME[cid]],
                       "description": "MapLibre style over this collection's overview COG "
                                      "(cog:// protocol), with the legend in its metadata."}
    thumb = cdir / "thumbnail.png"
    if thumb.exists():
        assets["thumbnail"] = {"href": "./thumbnail.png", "type": "image/png",
                               "roles": ["thumbnail"], "title": "Thumbnail",
                               "description": docs.THUMB_DESC[cid],
                               "file:size": thumb.stat().st_size,
                               "file:checksum": multihash(sha256_file(thumb))}
    for key in ("release-statement", "census-sources"):
        a = doc_asset(key, state)
        if a:
            assets[key] = a
    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json",
         "title": "WorldPop R2025A"},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json",
         "title": "WorldPop R2025A"},
        *doc_links("Collection"),
        {"rel": "license", "href": LICENSE_URL, "type": "text/html",
         "title": "Creative Commons Attribution 4.0 International"},
        {"rel": "license", "href": "https://hub.worldpop.org/data/licence.txt", "type": "text/plain",
         "title": "WorldPop's licence statement"},
        {"rel": "via", "href": meta["hub"], "type": "text/html",
         "title": "This product on the WorldPop Hub"},
        {"rel": "cite-as", "href": f"https://doi.org/{meta['doi']}", "type": "text/html",
         "title": f"DOI {meta['doi']}"},
    ]
    if cid in PRODUCTS:
        links.append({"rel": "canonical", "href": f"{API}/collections", "type": "application/json",
                      "title": "WorldPop STAC API collections (one per country)"})
        for iso, country, n in countries:
            links.append({"rel": "child", "href": f"./{iso.lower()}/catalog.json",
                          "type": "application/json", "title": f"{country} ({iso}), {n} years"})
    else:
        links.append({"rel": "canonical", "href": f"{API}/", "type": "application/json",
                      "title": "The WorldPop STAC API (it lists the country files, not these mosaics)"})
        for it in items:
            links.append({"rel": "item", "href": f"./{it['id']}/{it['id']}.json",
                          "type": "application/geo+json", "title": it["properties"]["title"]})
    for other in COLLECTIONS:
        if other != cid and other in docs.RELATED.get(cid, []):
            links.append({"rel": "related", "href": f"../{other}/collection.json",
                          "type": "application/json", "title": docs.collection_meta(other)["title"]})
    links += nav_links(f"{cid}/collection.json")
    exts = [PORTOLAN_SCHEMA, EXT["item_assets"], EXT["file"], EXT["proj"], EXT["sci"],
            EXT["contacts"]]
    if cid == "degree-of-urbanisation":
        exts.append(EXT["classification"])
    coll = {
        "type": "Collection", "stac_version": "1.1.0", "stac_extensions": exts,
        "id": cid, "title": meta["title"], "description": meta["description"],
        "keywords": meta["keywords"], "license": "CC-BY-4.0",
        "providers": providers(cid), "contacts": contacts(),
        "extent": {"spatial": {"bbox": [bbox]},
                   "temporal": {"interval": [[f"{years[0] if years else 2015}-01-01T00:00:00Z",
                                              f"{years[-1] if years else 2030}-01-01T00:00:00Z"]]}},
        "updated": state["synced"],
        "worldpop:source_updated": state.get("source_updated"),
        "sci:doi": meta["doi"], "sci:citation": meta["citation"],
        "summaries": {"worldpop:year": years, "worldpop:release": ["R2025A"]},
        "item_assets": item_assets(cid, items[:200]),
        "links": links, "assets": assets,
    }
    if cid in PRODUCTS:
        coll["summaries"]["worldpop:iso3"] = [c[0] for c in countries]
    return coll


def country_catalog(cid: str, iso: str, country: str, items: list[dict], state: dict) -> dict:
    title = f"{country} ({iso}): {PRODUCTS[cid]['short']}"
    return {
        "type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
        "id": f"{cid}-{iso.lower()}", "title": title,
        "description": (f"WorldPop R2025A {PRODUCTS[cid]['short'].lower()} for {country}, one "
                        f"item per year ({len(items)} items). Read the [agent guide](AGENTS.md) "
                        "before you query."),
        "updated": state["synced"],
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json",
             "title": "WorldPop R2025A"},
            {"rel": "parent", "href": "../collection.json", "type": "application/json",
             "title": PRODUCTS[cid]["title"]},
            *doc_links("Subcatalog"),
            {"rel": "via", "href": f"{API}/collections/{iso}", "type": "application/json",
             "title": f"{country} in the WorldPop STAC API"},
            *[{"rel": "item", "href": f"./{it['id']}/{it['id']}.json",
               "type": "application/geo+json", "title": it["properties"]["title"]}
              for it in items],
            *nav_links(f"{cid}/{iso.lower()}/catalog.json"),
        ],
    }


def root_catalog(state: dict) -> dict:
    return {
        "type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [PORTOLAN_SCHEMA],
        "id": "worldpop", "title": "WorldPop R2025A gridded population",
        "description": docs.ROOT_DESCRIPTION,
        "updated": state["synced"],
        "links": [
            {"rel": "root", "href": "./catalog.json", "type": "application/json",
             "title": "WorldPop R2025A"},
            {"rel": "self", "href": f"{PUBLIC}/catalog.json", "type": "application/json"},
            *doc_links("Catalog"),
            {"rel": "canonical", "href": f"{API}/", "type": "application/json",
             "title": "The WorldPop STAC API"},
            {"rel": "license", "href": LICENSE_URL, "type": "text/html", "title": "CC BY 4.0"},
            *[{"rel": "child", "href": f"./{cid}/collection.json", "type": "application/json",
               "title": docs.collection_meta(cid)["title"]} for cid in COLLECTIONS],
            {"rel": "related", "href": docs.WORLDPOP_H3, "type": "application/json",
             "title": "worldpop-h3: WorldPop 2025 totals on an H3 grid (another registry catalog)"},
            *nav_links("catalog.json"),
        ],
    }


# ------------------------------------------------------------------- build

def download_published(write: bool = True) -> bytes:
    """The published state's bytes; also saved as the local state if ``write``."""
    url = f"{PUBLIC}/sync/state.json.gz"
    with urllib.request.urlopen(url, timeout=300) as r:
        data = r.read()
    if write:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_bytes(data)
    print(f"state from {url}")
    return data


def write_parquet(path: Path, items: list[dict]) -> None:
    import rustac
    rustac.write_sync(str(path), items)


def finish_collection(cid: str, coll: dict, cdir: Path) -> None:
    dump(cdir / "styles" / "default.json", docs.style_for(cid))
    for key, rel in (("items", "items.parquet"), ("style", "styles/default.json")):
        p = cdir / rel
        coll["assets"][key].update({"file:size": p.stat().st_size,
                                    "file:checksum": multihash(sha256_file(p))})
    dump(cdir / "collection.json", coll)
    write_text(cdir / "README.md", docs.collection_readme(cid, coll))
    write_text(cdir / "AGENTS.md", docs.collection_agents(cid, coll))


def build(from_published: bool = False) -> dict:
    if from_published:
        download_published()
    state = load_state()
    files = state["files"]
    report = {"items": {}, "dropped_assets": [], "countries": {}}
    for cid in COUNTRY_COLLECTIONS:
        cdir = CATALOG / cid
        for sub in cdir.iterdir() if cdir.exists() else []:
            if sub.is_dir() and sub.name not in ("styles",):
                shutil.rmtree(sub)
        by_iso = defaultdict(list)
        for iso, recs in state["items"].items():
            for rec in recs:
                if rec["product"] == cid:
                    by_iso[iso].append(rec)
        rows, all_items, countries = [], [], []
        for iso in sorted(by_iso):
            recs = sorted(by_iso[iso], key=lambda r: r["year"])
            country = recs[0]["country"] or state["api"].get(iso, {}).get("title", iso)
            items = []
            for rec in recs:
                item, dropped = item_for(cid, rec, files)
                report["dropped_assets"] += dropped
                if not item["assets"]:
                    # Every file of this item is missing upstream: no item.
                    report.setdefault("dropped_items", []).append(item["id"])
                    continue
                items.append(item)
                rel = f"{cid}/{iso.lower()}/{item['id']}/{item['id']}.json"
                dump(CATALOG / rel, item)
                rows.append(absolute_links(item, rel))
            if not items:
                continue
            all_items += items
            dump(cdir / iso.lower() / "catalog.json", country_catalog(cid, iso, country, items, state))
            r, a = docs.country_docs(cid, iso, country, items)
            write_text(cdir / iso.lower() / "README.md", r)
            write_text(cdir / iso.lower() / "AGENTS.md", a)
            countries.append((iso, country, len(items)))
        n_expected = sum(len(v) for v in by_iso.values()) - sum(
            1 for i in report.get("dropped_items", []) if i in {r["id"] for v in by_iso.values() for r in v})
        if len(rows) != n_expected or not rows:
            raise SystemExit(f"{cid}: {len(rows)} items for {n_expected} records")
        write_parquet(cdir / "items.parquet", rows)
        # Counts the guides quote: items missing some of the usual assets.
        keys = set().union(*(it["assets"] for it in all_items)) - {"archive"}
        docs.FACTS[cid] = {
            "items": len(all_items),
            # Only where the collection has sex totals at all (the 1 km one has none).
            "no_sex_totals": sum(1 for it in all_items
                                 if SEX_TOTALS <= keys and not SEX_TOTALS <= set(it["assets"])),
            "other_gaps": sum(1 for it in all_items
                              if not (keys - SEX_TOTALS) <= set(it["assets"])),
            "other_gap_isos": sorted({it["properties"]["worldpop:iso3"] for it in all_items
                                      if not (keys - SEX_TOTALS) <= set(it["assets"])}),
            "max_band_bytes": max((a.get("file:size", 0) for it in all_items
                                   for k, a in it["assets"].items() if k != "archive"), default=0),
            "no_stats": sum(1 for it in all_items
                            if "data" in it["assets"] and not it["assets"]["data"].get("statistics")),
        }
        biggest = max(all_items, key=lambda it: max((a.get("file:size", 0) for k, a in it["assets"].items()
                                                     if k != "archive"), default=0), default=None)
        if biggest:
            iso3 = biggest["properties"]["worldpop:iso3"]
            docs.FACTS[cid]["max_band_iso"] = next(
                (name for i, name, _n in countries if i == iso3), iso3)
        rwa = next((it for it in all_items if it["properties"]["worldpop:iso3"] == "RWA" and it["properties"]["worldpop:year"] == 2025), None)
        if rwa and {"total_00", "total_01"} <= set(rwa["assets"]):
            docs.FACTS[cid]["rwa_u5_bytes"] = sum(rwa["assets"][k]["file:size"]
                                                 for k in ("total_00", "total_01"))
        coll = collection_for(cid, state, all_items, countries, cdir)
        finish_collection(cid, coll, cdir)
        report["items"][cid] = len(rows)
        report["countries"][cid] = len(countries)
        print(f"{cid}: {len(rows)} items in {len(countries)} countries", flush=True)

    # The two global collections: one item per year.
    for cid in (GLOBAL_ID, AGE_SEX_GLOBAL):
        cdir = CATALOG / cid
        for sub in cdir.iterdir() if cdir.exists() else []:
            if sub.is_dir() and sub.name != "styles" and not any(sub.glob("*.tif")):
                shutil.rmtree(sub)
        items, rows = [], []
        for year in YEARS:
            g = state.get("global", {}).get(str(year), {})
            if cid == GLOBAL_ID:
                if not g.get("cog"):
                    continue
                item = global_item(year, g, files)
            else:
                if not g.get("age_sex"):
                    continue
                item, dropped = agesex_global_item(year, g["age_sex"], files, g.get("cog"))
                report["dropped_assets"] += dropped
            for f in (cdir / item["id"]).glob("*.json"):
                f.unlink()
            rel = f"{cid}/{item['id']}/{item['id']}.json"
            dump(CATALOG / rel, item)
            items.append(item)
            rows.append(absolute_links(item, rel))
        if not rows:
            raise SystemExit(f"{cid}: no items; run tools/make_global_cogs.py first")
        write_parquet(cdir / "items.parquet", rows)
        coll = collection_for(cid, state, items, [], cdir)
        finish_collection(cid, coll, cdir)
        report["items"][cid] = len(rows)
        print(f"{cid}: {len(rows)} items", flush=True)

    dump(CATALOG / "catalog.json", root_catalog(state))
    write_text(CATALOG / "README.md", docs.root_readme(state, report))
    write_text(CATALOG / "AGENTS.md", docs.root_agents(state, report))
    print(f"dropped {len(report['dropped_assets'])} assets whose file is missing upstream")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--from-published", action="store_true",
                    help="download sync/state.json.gz from the bucket first")
    args = ap.parse_args()
    build(args.from_published)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
