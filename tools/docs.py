"""The prose of the catalog: descriptions, READMEs, agent guides and styles.

Every sentence here is quoted or paraphrased from a source named next to it,
measured by this mirror (the probes in tools/probe_upstream.py), or computed
from the state at build time. Sources:

- The release statement: WorldPop's R2025A release statement (common.RELEASE_STATEMENT), Sept 2025.
- The Hub: the WorldPop Hub REST records (hub.worldpop.org/rest/data/...).
- API: the WorldPop STAC API (api.stac.worldpop.org).
- GHSL: GHSL Data Package 2023, section 2.6.2 (DUG_SOURCE), for the
  Degree of Urbanisation class definitions.
"""
from __future__ import annotations

import re

from common import (API, CENSUS_SOURCES, GLOBAL, HOSTING, LICENSE_URL, PRODUCTS, PUBLIC,
                    RELEASE_STATEMENT, REPO)

WORLDPOP_H3 = "https://parquetry.geomermaids.com/worldpop/catalog/catalog.json"
AGE_SEX_GLOBAL_TITLE = "WorldPop global age and sex mosaics, 1 km (R2025A)"
DUG_SOURCE = ("https://web.archive.org/web/20250328084615/https://human-settlement.emergency."
              "copernicus.eu/documents/GHSL_Data_Package_2023.pdf")
GHS_DUG_TOOL = "https://human-settlement.emergency.copernicus.eu/tools.php"
BROWSE = "https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/"

RELATED = {
    "population-100m": ["population-1km", "age-sex-100m", "global-population-1km"],
    "population-1km": ["population-100m", "global-population-1km", "age-sex-1km"],
    "age-sex-100m": ["age-sex-1km", "population-100m"],
    "age-sex-1km": ["age-sex-100m", "age-sex-global-1km", "population-1km"],
    "degree-of-urbanisation": ["population-1km"],
    "global-population-1km": ["population-1km", "age-sex-global-1km"],
    "age-sex-global-1km": ["age-sex-1km", "global-population-1km"],
}

OVERVIEW_TITLE = {
    "population": "Population per 1 km cell, 2025: global overview built by this mirror",
    "under5": "Children under five per 1 km cell, 2025: global overview built by this mirror",
    "dug": "Degree of Urbanisation (GRID L2), 2025: global overview built by this mirror",
}
STYLE_TITLE = {
    "population": "People per 1 km cell, 2025, in seven classes",
    "under5": "Children under five per 1 km cell, 2025, in seven classes",
    "dug": "Degree of Urbanisation L2 classes, 2025",
}
ITEM_ASSET_TITLES = {"data": "Population count", "archive": "All bands of this item (ZIP)",
                     "grid_l1": "GRID Level 1 classes", "grid_l2": "GRID Level 2 classes",
                     "entities": "Settlement entities (ZIP)",
                     "statistics": "Population per class (ZIP)",
                     "source": "WorldPop's original global mosaic (GeoTIFF on data.worldpop.org)"}
# Release statement, Table 1: "not modelled due to classification as uninhabited
# or with static population totals".
TABLE1_NOT_MODELLED = ["ATF", "BVT", "CPT", "HMD", "IOT", "SGS", "SPR", "UMI", "VAT"]
THUMB_DESC = {
    "population-100m": "The Nile delta and Cairo: the 2025 population overview over Esri World Light Gray.",
    "population-1km": "India and Bangladesh: the 2025 population overview over Esri World Light Gray.",
    "global-population-1km": "Western Europe: the 2025 population overview over Esri World Light Gray.",
    "age-sex-100m": "Southern Nigeria: the 2025 under-five overview over Esri World Light Gray.",
    "age-sex-1km": "East Africa around Lake Victoria: the 2025 under-five overview over Esri World Light Gray.",
    "age-sex-global-1km": "The Yangtze delta and eastern China: the 2025 under-five overview over Esri World Light Gray.",
    "degree-of-urbanisation": "Mexico City and central Mexico: the 2025 GRID L2 overview over Esri World Light Gray.",
}
# Thumbnail frames: (centre lon, centre lat, width in degrees).
THUMB_FRAMES = {
    "population-100m": (31.2, 29.6, 6.0),
    "population-1km": (82.0, 23.5, 22.0),
    "global-population-1km": (6.0, 48.5, 18.0),
    "age-sex-100m": (6.0, 7.5, 9.0),
    "age-sex-1km": (33.0, -0.5, 14.0),
    "age-sex-global-1km": (115.0, 32.0, 14.0),
    "degree-of-urbanisation": (-99.3, 19.6, 5.0),
}


def nav_line(rel_json: str, repo_readme: bool = False) -> str:
    return (f"[Open in data browser]({BROWSE}{rel_json}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def fmt(n: int) -> str:
    return f"{n:,}"


# ---------------------------------------------------------------- metadata

_ACCESS = ("The rasters stay on data.worldpop.org, which serves whole files only: it ignores "
           "HTTP Range requests and sends no CORS headers, so download a file before you read it.")

_META = {
    "population-100m": {
        "keywords": ["population", "population count", "gridded population", "100 m",
                     "WorldPop", "Global2", "R2025A", "census", "UN WPP 2024"],
        "description": (
            "WorldPop's R2025A estimates of the number of people in each 3 arc-second cell "
            "(about 100 m at the equator), per country and per year from 2015 to 2030. One "
            "subcatalog per country, one item per year, each linking WorldPop's GeoTIFF in place. "
            + _ACCESS + " Read the [agent guide](AGENTS.md) before you query."),
    },
    "population-1km": {
        "keywords": ["population", "population count", "gridded population", "1 km",
                     "WorldPop", "Global2", "R2025A"],
        "description": (
            "WorldPop's R2025A population counts aggregated to 30 arc-second cells (about 1 km), "
            "per country and per year from 2015 to 2030: the same estimates as the 100 m product "
            "in files about a hundredth the size. " + _ACCESS
            + " Read the [agent guide](AGENTS.md) before you query."),
    },
    "age-sex-100m": {
        "keywords": ["age structure", "sex structure", "demography", "under five", "children",
                     "100 m", "WorldPop", "R2025A"],
        "description": (
            "WorldPop's R2025A estimates of people per 100 m cell by sex and by age group (under 1, "
            "1 to 4, then five-year groups up to 90 and over), per country and year from 2015 to "
            "2030: 60 to 62 GeoTIFFs per item. The archive is about 9 TB, so files carry their size "
            "but no checksum. " + _ACCESS + " Read the [agent guide](AGENTS.md) before you query."),
    },
    "age-sex-1km": {
        "keywords": ["age structure", "sex structure", "demography", "under five", "1 km",
                     "WorldPop", "R2025A"],
        "description": (
            "WorldPop's R2025A age and sex structures at about 1 km, per country and year from "
            "2015 to 2030: male, female and total counts for 20 age groups. " + _ACCESS
            + " Read the [agent guide](AGENTS.md) before you query."),
    },
    "degree-of-urbanisation": {
        "keywords": ["degree of urbanisation", "DEGURBA", "urban centre", "rural", "GHS-DUG",
                     "settlement typology", "WorldPop", "R2025A"],
        "description": (
            "Degree of Urbanisation classes per 1 km cell, per country and year from 2015 to 2030, "
            "computed by WorldPop from its R2025A population with the JRC's "
            f"[GHS-DUG tool]({GHS_DUG_TOOL}) (v6.8), in the Mollweide projection. Each item has the "
            "GRID level 1 and level 2 rasters and two ZIPs of entities and statistics. " + _ACCESS
            + " Read the [agent guide](AGENTS.md) before you query."),
    },
    "global-population-1km": {
        "keywords": ["population", "global mosaic", "COG", "cloud-optimized GeoTIFF", "1 km",
                     "WorldPop", "R2025A"],
        "description": (
            "WorldPop's R2025A global population mosaics at about 1 km, one per year from 2015 to "
            "2030, rewritten by this mirror as cloud-optimized GeoTIFFs hosted on Source "
            "Cooperative with CORS and range reads, so you can read a window without downloading "
            "an original of about 290 MB. Each item also links WorldPop's original file while the server has it. Read the "
            "[agent guide](AGENTS.md) before you query."),
    },
    "age-sex-global-1km": {
        "keywords": ["age structure", "sex structure", "global mosaic", "1 km", "WorldPop",
                     "R2025A"],
        "description": (
            "WorldPop's R2025A global age and sex mosaics at about 1 km: for each year from 2015 to "
            "2030, 60 GeoTIFFs (male, female and total for 20 age groups) linked in place. These "
            "mosaics are on the WorldPop Hub but not in its STAC API. " + _ACCESS
            + " Read the [agent guide](AGENTS.md) before you query."),
    },
}


def collection_meta(cid: str) -> dict:
    if cid in PRODUCTS:
        p = PRODUCTS[cid]
        cit = p["citation"] or DUG_CITATION
        return {"title": p["title"], "doi": p["doi"], "hub": p["hub"], "citation": cit, **_META[cid]}
    if cid == GLOBAL["id"]:
        return {"title": GLOBAL["title"], "doi": GLOBAL["doi"], "hub": GLOBAL["hub"],
                "citation": GLOBAL["citation"], **_META[cid]}
    return {"title": AGE_SEX_GLOBAL_TITLE, "doi": "10.5258/SOTON/WP00846",
            "hub": "https://hub.worldpop.org/geodata/listing?id=138",
            "citation": AGE_SEX_GLOBAL_CITATION, **_META[cid]}


DUG_CITATION = ("Bondarenko M., Zhang W., Tejedor-Garavito N., Nosatiuk B., Tatem A., Sorichetta A.. "
                "Degree of Urbanisation classes using WorldPop Global2 R2025A population data with "
                "the GHSL GHS-DUG tool. DEGURBA Project - Funded by European Commission. WorldPop - "
                "School of Geography and Environmental Science, University of Southampton 2026. "
                "DOI:10.5258/SOTON/WP00879")
AGE_SEX_GLOBAL_CITATION = (
    "Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., "
    "Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A.. 2025. The "
    "spatial distribution of population broken down by gender and age groupings in 2015-2030 at "
    "a resolution of 30 arc (approximately 1km at the equator) R2025A version v1. Global "
    "Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). "
    "WorldPop - School of Geography and Environmental Science, University of Southampton. "
    "DOI:10.5258/SOTON/WP00846")

ROOT_DESCRIPTION = (
    "A Portolan mirror of [WorldPop](https://www.worldpop.org)'s R2025A Global2 gridded "
    "population data: counts of people per 100 m and 1 km cell, by sex and age group, and "
    "Degree of Urbanisation classes, for each year from 2015 to 2030 and every country WorldPop "
    "modelled. Built from the [WorldPop STAC API](https://api.stac.worldpop.org), with item "
    "indexes, overviews, and cloud-optimized copies of the global 1 km mosaics. Read the "
    "[agent guide](AGENTS.md) before you query.")


def overview_description(cid: str, theme: str) -> str:
    src = {
        "population": "WorldPop's 2025 global population mosaic (1 km)",
        "under5": "the sum of WorldPop's 2025 global mosaics for total ages 0-12 months and 1-4 years (1 km)",
        "dug": "WorldPop's 2025 GRID L2 rasters of every country, reprojected from Mollweide with nearest-neighbour",
    }[theme]
    return (f"An 8-bit RGBA picture of {src}, in the legend colours of the default style, with "
            "alpha 0 where the source has no data. Built by tools/make_overview.py. Its pixels "
            "are colours, not counts: use the rasters for analysis.")


# ----------------------------------------------------------------- styles

def _legend(theme: str) -> list[dict]:
    from build_catalog import DUG_L2, POP_BINS, U5_BINS
    if theme == "dug":
        return [{"value": c[0], "label": c[2], "color": "#" + c[3]} for c in DUG_L2]
    bins = POP_BINS if theme == "population" else U5_BINS
    out = []
    for lo, hi, colour in bins:
        label = f"{lo:g} to {hi:g}" if hi is not None else f"{lo:g} and more"
        out.append({"label": label, "color": colour})
    return out


def style_for(cid: str) -> dict:
    from build_catalog import OVERVIEW_THEME
    theme = OVERVIEW_THEME[cid]
    unit = {"population": "people per 1 km cell", "under5": "children under five per 1 km cell",
            "dug": "Degree of Urbanisation class"}[theme]
    return {
        "version": 8,
        "name": f"{collection_meta(cid)['title']}: {STYLE_TITLE[theme]}",
        "metadata": {
            "portolan:description": (f"{STYLE_TITLE[theme]}, from this collection's overview COG "
                                     "(RGBA, legend colours baked in). No data is transparent. "
                                     "Needs maplibre-cog-protocol for cog:// sources."),
            "portolan:legend": {"title": unit, "entries": _legend(theme)},
        },
        "sources": {
            "basemap": {"type": "raster", "tileSize": 256,
                        "attribution": "Esri, HERE, Garmin, (c) OpenStreetMap contributors",
                        "tiles": ["https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
                                  "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"]},
            "worldpop": {"type": "raster", "tileSize": 256,
                         "url": f"cog://{PUBLIC}/{cid}/overview.tif",
                         "attribution": "WorldPop, University of Southampton (CC BY 4.0)"},
        },
        "layers": [
            {"id": "basemap", "type": "raster", "source": "basemap"},
            {"id": "worldpop", "type": "raster", "source": "worldpop",
             "paint": {"raster-resampling": "nearest", "raster-opacity": 0.9}},
        ],
    }


def legend_table(theme: str) -> str:
    unit = {"population": "People per 1 km cell", "under5": "Children under five per 1 km cell",
            "dug": "GRID L2 class"}[theme]
    rows = [f"| {unit} | Colour |", "|---|---|"]
    for e in _legend(theme):
        label = f"{e['value']}: {e['label']}" if "value" in e else e["label"]
        rows.append(f"| {label} | `{e['color']}` |")
    return "\n".join(rows)


# ------------------------------------------------------------ shared bits

def items_url(cid: str) -> str:
    return f"{PUBLIC}/{cid}/items.parquet"


def citation_block(cid: str) -> str:
    m = collection_meta(cid)
    return "\n".join([
        "## License and citation",
        "",
        f"[CC BY 4.0]({LICENSE_URL}). WorldPop states that all its datasets use this license "
        "([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop "
        "asks on its Hub record:",
        "",
        f"> {m['citation']}",
        "",
    ])


def under5_python(iso: str = "RWA", district: str = "Gasabo") -> str:
    return re.sub(r"\n{3,}", "\n\n", _under5_python(iso, district))


def _under5_python(iso: str, district: str) -> str:
    return f'''```python
# Children under five (total, ages 0-12 months plus 1-4 years) in {district} district,
# Rwanda, in 2025, from the 100 m age and sex rasters.
import json, tempfile, time, urllib.error, urllib.request
import duckdb, rasterio, rasterio.mask


{chr(10).join(DOWNLOAD_LINES)}


items = "{items_url("age-sex-100m")}"
hrefs = duckdb.sql(f"""
    SELECT assets.total_00.href, assets.total_01.href
    FROM read_parquet('{{items}}')
    WHERE "worldpop:iso3" = '{iso}' AND "worldpop:year" = 2025
""").fetchall()[0]

# geoBoundaries ADM2 (gbOpen, CC BY 4.0) for the district polygon.
adm2 = json.load(urllib.request.urlopen(
    "https://github.com/wmgeolab/geoBoundaries/raw/main/releaseData/gbOpen/{iso}/ADM2/"
    "geoBoundaries-{iso}-ADM2.geojson"))
shape = next(f["geometry"] for f in adm2["features"] if f["properties"]["shapeName"] == "{district}")

total = 0.0
for href in hrefs:
    # data.worldpop.org ignores Range requests: download each file whole.
    with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
        tmp.write(download(href)); tmp.flush()
        with rasterio.open(tmp.name) as ds:
            band, _ = rasterio.mask.mask(ds, [shape], crop=True, filled=False)
            total += float(band.sum())
print(f"{district}, 2025, under five: {{total:,.0f}}")
```'''


def _n_items(coll: dict) -> str:
    """The collection's item count, measured by the build."""
    return f"{FACTS[coll['id']]['items']:,}"


def _stats_line(coll: dict) -> str:
    n = sum(1 for link in coll["links"] if link["rel"] == "child")
    return n


# -------------------------------------------------------------- READMEs

def _items_table(cid: str) -> str:
    return (f"| `items.parquet` | [{items_url(cid)}]({items_url(cid)}) | stac-geoparquet index, one row "
            "per item |")


def collection_readme(cid: str, coll: dict) -> str:
    m = collection_meta(cid)
    theme = __import__("build_catalog").OVERVIEW_THEME[cid]
    countries = _stats_line(coll)
    n_items = None
    head = [f"# {m['title']}", "", nav_line(f"{cid}/collection.json"), "",
            coll["description"].replace(" Read the [agent guide](AGENTS.md) before you query.", ""),
            "", "Read the [agent guide](AGENTS.md) before you query.", ""]
    body = _README_BODY[cid](coll, countries)
    files = ["## Files", "",
             "| Asset | Where | What |", "|---|---|---|",
             _items_table(cid),
             f"| `overview.tif` | [{PUBLIC}/{cid}/overview.tif]({PUBLIC}/{cid}/overview.tif) | "
             f"{OVERVIEW_TITLE[theme]} (RGBA COG) |",
             f"| Release statement | [PDF]({RELEASE_STATEMENT}) | How R2025A was made; limitations |",
             f"| Census sources | [XLSX]({CENSUS_SOURCES}) | WorldPop's inputs per country |", ""]
    legend = ["## Map legend", "",
              f"The default style draws the overview. {STYLE_TITLE[theme]}:", "",
              legend_table(theme), "",
              "The class breaks and colours are this mirror's choice, picked to separate empty "
              "land, villages, towns and cities." if theme != "dug" else
              "The colours are this mirror's choice. The class names are the GHSL's (see the "
              "agent guide).", ""]
    provenance = ["## Provenance", "",
                  f"Producer: WorldPop, University of Southampton ([product page]({m['hub']})). "
                  f"Harvested from the [WorldPop STAC API]({API}) and data.worldpop.org by "
                  f"[this repository]({REPO}); the sync re-reads the API every week (see the "
                  f"[repository README]({REPO}#how-this-mirror-stays-current)). The time of the "
                  "last sync is `updated` in collection.json; `worldpop:source_updated` is the "
                  "newest `last_modified` the API reports.", ""]
    _ = n_items
    return "\n".join(head + body + files + legend + provenance + [citation_block(cid)])


def _readme_pop100(coll, countries):
    return [
        "## What the data shows",
        "",
        "Each pixel holds WorldPop's estimate of the number of people living in that cell on 1 "
        "January of the item's year (the release statement: estimates are \"constrained at the national level to the "
        "January 1st estimates\" of the UN World Population Prospects 2024). WorldPop distributes "
        "census and official projection counts for administrative units onto the grid with a "
        "random forest dasymetric model, using covariates such as building footprints and settlement "
        "growth (release statement, \"Inputs\"). The years after the latest census are projections.",
        "",
        f"There are {countries} country subcatalogs and {_n_items(coll)} items (one per country and year). A country's items share one grid, so a "
        "pixel-by-pixel difference between two years is possible, but WorldPop warns that "
        "\"comparisons between timepoints should be undertaken with care, especially at small area "
        "scales\" (release statement).",
        "",
        "## Quickstart",
        "",
        "```sql",
        "-- The 2025 file for Kenya, and its size",
        "SELECT id, assets.data.href AS href, assets.data.\"file:size\" AS bytes",
        f"FROM read_parquet('{items_url('population-100m')}')",
        "WHERE \"worldpop:iso3\" = 'KEN' AND \"worldpop:year\" = 2025;",
        "```",
        "",
        "## Known limitations",
        "",
        "- The files are tiled GeoTIFFs, not COGs, on a server without range reads: a reader "
        f"fetches the whole file (the largest, {FACTS.get('population-100m', {}).get('max_band_iso', 'one country')}, "
        f"is {FACTS.get('population-100m', {}).get('max_band_bytes', 0) / 1e9:.1f} GB per year).",
        "- R2025A is an \"alpha version\" that \"may change over the coming year\" (release statement).",
        "- The grid differs from WorldPop's older Global1 (2000-2020) grid, so cells do not line "
        "up across the two (release statement).",
        "",
    ]


def _readme_pop1k(coll, countries):
    return [
        "## What the data shows",
        "",
        "People per 30 arc-second cell on 1 January of each year, per country. WorldPop's "
        "Hub lists this product as \"Individual countries 2015-2030 (1km resolution) R2025A v1\" "
        "(WorldPop Hub). The 1 km files are small (kilobytes to tens of MB), which makes this the practical "
        f"choice for national and regional maps. The collection has {countries} country subcatalogs and {_n_items(coll)} items.",
        "",
        "## Quickstart",
        "",
        "```sql",
        "-- Countries ranked by the size of their 2030 file",
        "SELECT \"worldpop:iso3\" AS iso3, assets.data.\"file:size\" AS bytes",
        f"FROM read_parquet('{items_url('population-1km')}')",
        "WHERE \"worldpop:year\" = 2030",
        "ORDER BY bytes DESC LIMIT 5;",
        "```",
        "",
        "## Known limitations",
        "",
        "- The file names end in `_UA` and sit in `1km_ua/` folders. WorldPop's release statement "
        "does not define `UA`; the Hub lists these files as the 1 km product without a qualifier.",
        "- WorldPop's STAC items label this product's resolution \"3 arc\", which is the 100 m value; "
        "the pixel size in `proj:transform` (1/120 degree) is the right one.",
        "",
    ]


def _readme_as100(coll, countries):
    return [
        "## What the data shows",
        "",
        "Each item is one country and year. Its assets are one raster per sex (`male_`, "
        "`female_`, `total_`) and age group, keyed by the group's lower bound: `00` is 0 to 12 "
        "months, `01` is 1 to 4 years, `05` is 5 to 9, and so on to `90`, 90 years and over (release statement, "
        "\"File Descriptions\"). Most 100 m items also have `total_female` and `total_male`, all "
        "ages of one sex, and `archive`, a ZIP of every band.",
        "",
        "The number of children under five is `total_00` plus `total_01`. "
        f"The collection has {countries} country subcatalogs and {_n_items(coll)} items.",
        "",
        "## Quickstart: children under five in one district",
        "",
        under5_python(),
        "",
        *download_line(),
        "",
        "## Known limitations",
        "",
        "- About 9 TB of rasters: this mirror did not download them, so assets carry the size from "
        "an HTTP HEAD request and no checksum.",
        "- WorldPop's STAC asset titles name the second group \"1-5 years\" and the third "
        "\"5-10 years\". The release statement defines them as 1 to 4 and 5 to 9 years; this "
        "catalog's titles follow the release statement.",
        "- WorldPop's STAC description of these items says \"30 arc (approximately 1km)\"; the "
        "pixels are 3 arc-seconds.",
        "",
    ]


def _readme_as1k(coll, countries):
    return [
        "## What the data shows",
        "",
        "The 1 km version of the age and sex structures: for each country and year, 60 rasters "
        "(male, female and total for 20 age groups) and a ZIP of all of them. A 1 km band of a "
        f"large country is up to tens of MB, against hundreds at 100 m. The collection has {countries} country subcatalogs and {_n_items(coll)} items.",
        "",
        "## Quickstart",
        "",
        "```sql",
        "-- Every under-five band of Ghana's 2020 item",
        "SELECT assets.male_00.href, assets.male_01.href,",
        "       assets.female_00.href, assets.female_01.href",
        f"FROM read_parquet('{items_url('age-sex-1km')}')",
        "WHERE \"worldpop:iso3\" = 'GHA' AND \"worldpop:year\" = 2020;",
        "```",
        "",
        "## Known limitations",
        "",
        "- No checksums (about 340 GB): sizes come from HTTP HEAD requests.",
        *gaps_line("age-sex-1km"),
        "",
    ]


def _readme_dug(coll, countries):
    return [
        "## What the data shows",
        "",
        "The Degree of Urbanisation classifies 1 km cells by population density, size and "
        "contiguity. WorldPop ran the JRC's GHS-DUG tool (v6.8) on its R2025A population "
        "(API item description). Level 1 has three classes, level 2 has eight; their definitions "
        f"are the GHSL's ([GHSL Data Package 2023]({DUG_SOURCE}), section 2.6.2):",
        "",
        "| L2 | Class | L1 |",
        "|---|---|---|",
        "| 30 | Urban centre: contiguous cells of at least 1,500 inhabitants per km² and at least 50,000 inhabitants | 3, urban centre |",
        "| 23 | Dense urban cluster: at least 1,500 per km², 5,000 to 50,000 inhabitants | 2, urban cluster |",
        "| 22 | Semi-dense urban cluster: at least 900 per km² and 2,500 inhabitants, 2 km from a denser cluster | 2 |",
        "| 21 | Suburban or peri-urban: other cells of an urban cluster | 2 |",
        "| 13 | Rural cluster: at least 300 per km², 500 to 5,000 inhabitants | 1, rural |",
        "| 12 | Low density rural: at least 50 per km² | 1 |",
        "| 11 | Very low density rural: under 50 per km² | 1 |",
        "| 10 | Water: over half permanent water, not populated nor built | 1 |",
        "",
        f"The collection has {countries} country subcatalogs and {_n_items(coll)} items. The `entities` ZIP holds the settlement entities as raster and "
        "vector files; `statistics` holds population per class (API asset descriptions).",
        "",
        "## Quickstart",
        "",
        "```sql",
        "-- France's GRID L2 raster for each year",
        "SELECT \"worldpop:year\" AS year, assets.grid_l2.href AS href",
        f"FROM read_parquet('{items_url('degree-of-urbanisation')}')",
        "WHERE \"worldpop:iso3\" = 'FRA' ORDER BY year;",
        "```",
        "",
        "## Known limitations",
        "",
        "- WorldPop publishes the class codes but not their names; the names above are the "
        "GHSL's definitions for the same codes. The GHSL product page was unreachable when this "
        "catalog was built, so the citation is an archived copy.",
        "- The rasters are in Mollweide (ESRI:54009) while every other product is in EPSG:4326.",
        "",
    ]


def _readme_global(coll, countries):
    return [
        "## What the data shows",
        "",
        "One item per year: the whole world's population per 30 arc-second cell, 84°N to 60°S "
        "(the release statement: the mastergrid covers \"all major landmasses between 84°N and 60°S\"). This is "
        "the only product in the catalog that is cloud-native: the COGs are on Source "
        "Cooperative with range reads and CORS, so GDAL, rasterio, QGIS or a browser can read a "
        "window of them directly.",
        "",
        "## Quickstart",
        "",
        "```python",
        "# People within the Kampala bounding box in 2025, read over HTTP without a download.",
        "import rasterio",
        "from rasterio.windows import from_bounds",
        f"url = \"{PUBLIC}/global-population-1km/global_pop_2025_CN_1km_R2025A_UA_v1/"
        "global_pop_2025_CN_1km_R2025A_UA_v1.tif\"",
        "with rasterio.open(url) as ds:",
        "    win = from_bounds(32.45, 0.20, 32.75, 0.45, ds.transform)",
        "    block = ds.read(1, window=win, masked=True)",
        "print(f\"{block.sum():,.0f} people\")",
        "```",
        "",
        "## Known limitations",
        "",
        "- The internal overviews average the per-cell counts. Sum full-resolution pixels for "
        "totals.",
        "- WorldPop also serves a `1km/` mosaic beside the `1km_ua/` one. The Hub lists only "
        "`1km_ua`, so only that one is converted here.",
        "",
    ]


def _readme_asglobal(coll, countries):
    return [
        "## What the data shows",
        "",
        "Each item is one year of the world's age and sex structure at 1 km: 60 global "
        "rasters (male, female and total for 20 age groups). The Hub lists these as \"Global "
        "mosaics 2015-2030 (1km resolution) R2025A v1\" (WorldPop Hub); WorldPop's STAC API does not "
        "have them, so this catalog adds them from the Hub's file lists.",
        "",
        "## Quickstart",
        "",
        "```sql",
        "-- The two under-five bands for 2030",
        "SELECT assets.total_00.href, assets.total_01.href",
        f"FROM read_parquet('{items_url('age-sex-global-1km')}')",
        "WHERE \"worldpop:year\" = 2030;",
        "```",
        "",
        "## Known limitations",
        "",
        "- Each band is a 280 MB tiled GeoTIFF that must be downloaded whole; there are no "
        "COG copies (about 265 GB for all years).",
        "- No checksums: sizes come from HTTP HEAD requests.",
        "",
    ]


_README_BODY = {"population-100m": _readme_pop100, "population-1km": _readme_pop1k,
                "age-sex-100m": _readme_as100, "age-sex-1km": _readme_as1k,
                "degree-of-urbanisation": _readme_dug, "global-population-1km": _readme_global,
                "age-sex-global-1km": _readme_asglobal}


# The retrying download every recipe that reads data.worldpop.org uses.
DOWNLOAD_LINES = [
    "def download(url):",
    "    # data.worldpop.org answers 503 when busy: wait and retry.",
    "    for attempt in range(6):",
    "        try:",
    "            return urllib.request.urlopen(url, timeout=300).read()",
    "        except urllib.error.HTTPError as err:",
    "            if err.code != 503 or attempt == 5:",
    "                raise",
    "            time.sleep(15 * (attempt + 1))",
    "",
]


# ---------------------------------------------------------- agent guides

# Counts measured on the tree being built; tools/build_catalog.py fills it.
FACTS: dict[str, dict] = {}


def download_line() -> list[str]:
    f = FACTS.get("age-sex-100m", {})
    if not f.get("rwa_u5_bytes"):
        return []
    return [f"The script downloads {f['rwa_u5_bytes'] / 1e6:.0f} MB (two bands) for Rwanda. The "
            f"largest band of the collection is {f['max_band_bytes'] / 1e6:,.0f} MB. When this "
            "mirror ran it in December 2026, it printed `Gasabo, 2025, under five: 132,506`."]


def stats_line(cid: str) -> list[str]:
    f = FACTS.get(cid, {})
    if not f.get("no_stats"):
        return []
    return [f"- {f['no_stats']} of the {f['items']:,} items have no upstream statistics, so "
            "their `data` asset has none; the others carry WorldPop's `statistics`."]


def gaps_line(cid: str) -> list[str]:
    f = FACTS.get(cid, {})
    if not f.get("no_sex_totals") and not f.get("other_gaps"):
        return []
    parts = []
    if f.get("no_sex_totals"):
        parts.append(f"{f['no_sex_totals']} have no `total_female` or `total_male`")
    if f.get("other_gaps"):
        isos = f.get("other_gap_isos", [])
        where = f" ({', '.join(isos)})" if 0 < len(isos) <= 5 else ""
        parts.append(f"{f['other_gaps']} lack some age band{where}")
    return [f"- Of the {f['items']:,} items, {' and '.join(parts)}: WorldPop's API does not list "
            "those files, or the server no longer has them (\"Missing files\" in the root agent "
            "guide). Check for NULL asset structs."]


def collection_agents(cid: str, coll: dict) -> str:
    m = collection_meta(cid)
    rel = [link for link in coll["links"] if link["rel"] == "related"]
    lines = [f"# Agent guide: {m['title']}", "",
             "Shared facts (access limits, units, nodata, the item index schema) are in the "
             "[catalog agent guide](../AGENTS.md). This guide covers what is specific to this "
             "collection.", ""]
    lines += _AGENTS_BODY[cid]()
    if rel:
        lines += ["## Related collections", ""]
        lines += [f"- [{link['title']}]({link['href'].replace('collection.json', 'AGENTS.md')})"
                  for link in rel]
        lines.append("")
    return "\n".join(lines)


def _agents_pop100():
    return [
        "## Layout",
        "",
        "`<iso3>/<item id>/<item id>.json`, one item per country and year, with one asset, "
        "`data`. Item ids are WorldPop's (`ken_pop_2025_CN_100m_R2025A_v1`).",
        "",
        "## Recipes",
        "",
        "```sql",
        "-- WorldPop's per-file statistics, from the index (a national total needs the pixels):",
        "SELECT \"worldpop:iso3\" AS iso3, \"worldpop:year\" AS year,",
        "       assets.data.statistics.maximum AS max_people_per_cell",
        f"FROM read_parquet('{items_url('population-100m')}')",
        "WHERE \"worldpop:iso3\" IN ('NGA', 'ETH') AND \"worldpop:year\" IN (2015, 2030)",
        "ORDER BY iso3, year;",
        "```",
        "",
        "```bash",
        "# Download one file and print its population total (Malta, 2020).",
        "# The nodata cells (-99999) are masked, so the sum counts people only.",
        "# The commands are chained: a failed download stops before the read.",
        "# It printed 514526 when this mirror ran it in December 2026.",
        "curl -fsS --retry 6 --retry-delay 15 -o mlt_2020.tif.part https://data.worldpop.org/GIS/"
        "Population/Global_2015_2030/R2025A/2020/MLT/v1/100m/constrained/mlt_pop_2020_CN_100m_R2025A_v1.tif \\",
        "  && mv mlt_2020.tif.part mlt_2020.tif \\",
        "  && python -c \"import rasterio; print(round(float(rasterio.open('mlt_2020.tif')"
        ".read(1, masked=True).sum())))\"",
        "```",
        "",
        "## Quirks",
        "",
        "- `statistics` on the `data` asset are copied from WorldPop's STAC; the API marks some "
        "as computed from a sample (`stats:sample_factor` upstream).",
        "- Cells over the sea and outside the country are nodata (-99999). A cell inside the "
        "country with no settlement is 0.",
        "- The 100 m grid is 1/1200 degree in EPSG:4326, so a cell is about 93 m wide at the "
        "equator and narrower toward the poles: counts are per cell, not per km².",
        "",
    ]


def _agents_pop1k():
    return [
        "## Layout",
        "",
        "Same layout as `population-100m`, with ids like `ken_pop_2025_CN_1km_R2025A_UA_v1`.",
        "",
        "## Recipe: a national total from the 1 km file",
        "",
        "```python",
        "import tempfile, time, urllib.error, urllib.request, duckdb, rasterio",
        "",
        *DOWNLOAD_LINES,
        f"items = \"{items_url('population-1km')}\"",
        "href = duckdb.sql(f\"\"\"SELECT assets.data.href FROM read_parquet('{items}')",
        "    WHERE \"worldpop:iso3\" = 'NPL' AND \"worldpop:year\" = 2025\"\"\").fetchall()[0][0]",
        "with tempfile.NamedTemporaryFile(suffix=\".tif\") as tmp:",
        "    tmp.write(download(href)); tmp.flush()",
        "    with rasterio.open(tmp.name) as ds:",
        "        print(f\"Nepal 2025: {ds.read(1, masked=True).sum():,.0f} people\")",
        "```",
        "",
        "## Quirks",
        "",
        "- The 1 km and 100 m grids nest (ten 100 m cells per 1 km cell side), but the 1 km "
        "files' extent can be a little larger than the 100 m ones.",
        *stats_line("population-1km"),
        "",
    ]


def _agents_as100():
    return [
        "## Layout",
        "",
        "One item per country and year. Asset keys: `male_<age>`, `female_<age>`, `total_<age>` "
        "for ages `00`, `01`, `05`, `10` ... `90`, plus `total_female`, `total_male` and "
        "`archive`. WorldPop's own keys end in the year (`male_00_2025`); this catalog drops it "
        "so one key means the same band in every year.",
        "",
        "## Recipes",
        "",
        "The district recipe in the [README](README.md#quickstart-children-under-five-in-one-district) "
        "joins this index to geoBoundaries polygons. To list every band of one item:",
        "",
        "```sql",
        "SELECT unnest(map_keys(assets)) AS band",
        "FROM (SELECT to_json(assets)::MAP(VARCHAR, JSON) AS assets",
        f"      FROM read_parquet('{items_url('age-sex-100m')}')",
        "      WHERE \"worldpop:iso3\" = 'RWA' AND \"worldpop:year\" = 2025);",
        "```",
        "",
        "## Quirks",
        "",
        *gaps_line("age-sex-100m"),
        "- `archive` repeats the bands in one ZIP; it is the cheapest way to fetch a whole item "
        "(one request), but it cannot be read in place.",
        "",
    ]


def _agents_as1k():
    return [
        "## Layout",
        "",
        "As `age-sex-100m`, without `total_female` and `total_male`.",
        "",
        "## Recipe: under-five share of the population, by country",
        "",
        "Join this collection to `population-1km` on `worldpop:iso3` and `worldpop:year`, then "
        "read the three rasters of a country:",
        "",
        "```sql",
        "SELECT a.\"worldpop:iso3\" AS iso3, p.assets.data.href AS population,",
        "       a.assets.total_00.href AS under_1, a.assets.total_01.href AS age_1_4",
        f"FROM read_parquet('{items_url('age-sex-1km')}') a",
        f"JOIN read_parquet('{items_url('population-1km')}') p",
        "  USING (\"worldpop:iso3\", \"worldpop:year\")",
        "WHERE \"worldpop:year\" = 2025 AND \"worldpop:iso3\" IN ('NER', 'JPN');",
        "```",
        "",
        "## Quirks",
        "",
        "- The sum of the 20 total bands of a cell equals that cell in `population-1km` only up "
        "to rounding; WorldPop does not state that the two are forced to agree.",
        "",
    ]


def _agents_dug():
    return [
        "## Layout",
        "",
        "One item per country and year with `grid_l1`, `grid_l2` (uint8 GeoTIFFs), `entities` "
        "and `statistics` (ZIPs). Item ids are `<ISO3>_DUG_<year>`.",
        "",
        "## CRS",
        "",
        "Mollweide equal-area (ESRI:54009), 1,000 m cells. `proj:transform` is in metres. "
        "Reproject with nearest-neighbour only: the values are class codes.",
        "",
        "## Recipe",
        "",
        "```python",
        "# Share of Kenya's 1 km cells per L2 class, 2025.",
        "import tempfile, time, urllib.error, urllib.request, duckdb, numpy as np, rasterio",
        "",
        *DOWNLOAD_LINES,
        f"items = \"{items_url('degree-of-urbanisation')}\"",
        "href = duckdb.sql(f\"\"\"SELECT assets.grid_l2.href FROM read_parquet('{items}')",
        "    WHERE \"worldpop:iso3\" = 'KEN' AND \"worldpop:year\" = 2025\"\"\").fetchall()[0][0]",
        "with tempfile.NamedTemporaryFile(suffix=\".tif\") as tmp:",
        "    tmp.write(download(href)); tmp.flush()",
        "    with rasterio.open(tmp.name) as ds:",
        "        a = ds.read(1, masked=True).compressed()",
        "codes, counts = np.unique(a, return_counts=True)",
        "print(dict(zip(codes.tolist(), (counts / counts.sum()).round(3).tolist())))",
        "```",
        "",
        "## Quirks",
        "",
        f"- The class definitions are cited from the [GHSL Data Package 2023]({DUG_SOURCE}); "
        "WorldPop's items only list the codes.",
        "- The API's statistics on these items (min, max, mean of class codes) are not "
        "meaningful for categories and are not carried over.",
        "",
    ]


def _agents_global():
    return [
        "## Layout",
        "",
        "`<item id>/<item id>.json` and the COG beside it, one per year. Each item has `data` "
        "(the COG, hosted here) and, while data.worldpop.org still serves it, `source` "
        "(WorldPop's original, with its sha256).",
        "",
        "## Recipes",
        "",
        "```bash",
        "# GDAL reads the COG in place; this prints the size and a block summary.",
        f"gdalinfo /vsicurl/{PUBLIC}/global-population-1km/global_pop_2020_CN_1km_R2025A_UA_v1/"
        "global_pop_2020_CN_1km_R2025A_UA_v1.tif | head -20",
        "```",
        "",
        "```python",
        "# Change in people around Lagos between 2015 and 2030, from two COGs.",
        "import rasterio",
        "from rasterio.windows import from_bounds",
        f"base = \"{PUBLIC}/global-population-1km\"",
        "tot = {}",
        "for y in (2015, 2030):",
        "    name = f\"global_pop_{y}_CN_1km_R2025A_UA_v1\"",
        "    with rasterio.open(f\"{base}/{name}/{name}.tif\") as ds:",
        "        w = from_bounds(3.0, 6.3, 3.7, 6.8, ds.transform)",
        "        tot[y] = float(ds.read(1, window=w, masked=True).sum())",
        "print({y: f\"{v:,.0f}\" for y, v in tot.items()})",
        "```",
        "",
        "## Quirks",
        "",
        "- The COGs keep WorldPop's grid exactly (origin -180, 84; 1/120 degree); only the "
        "tiling, compression and overviews change. `source` and `data` hold the same values.",
        "",
    ]


def _agents_asglobal():
    return [
        "## Layout",
        "",
        "`<item id>/<item id>.json`, one per year, ids `global_agesex_<year>_CN_1km_R2025A_UA_v1`. "
        "Asset keys follow the country collections (`male_00` ... `total_90`).",
        "",
        "## Recipe",
        "",
        "```sql",
        "-- Bytes to download for one full year of bands",
        "SELECT \"worldpop:year\" AS year,",
        "       list_sum([CAST(v->>'$.\"file:size\"' AS BIGINT)",
        "                 FOR v IN map_values(to_json(assets)::MAP(VARCHAR, JSON))]) AS bytes",
        f"FROM read_parquet('{items_url('age-sex-global-1km')}')",
        "ORDER BY year LIMIT 3;",
        "```",
        "",
        "## Quirks",
        "",
        "- The Hub record lists the files; this mirror checks each with HTTP HEAD and drops any "
        "that the server does not have.",
        "",
    ]


_AGENTS_BODY = {"population-100m": _agents_pop100, "population-1km": _agents_pop1k,
                "age-sex-100m": _agents_as100, "age-sex-1km": _agents_as1k,
                "degree-of-urbanisation": _agents_dug, "global-population-1km": _agents_global,
                "age-sex-global-1km": _agents_asglobal}


# --------------------------------------------------------- country docs

def md_text(s: str) -> str:
    """Upstream text made inert in Markdown: no links, code, HTML or emphasis."""
    return re.sub(r"([\\`*_{}\[\]<>()#|!])", r"\\\1", str(s))


def country_docs(cid: str, iso: str, country: str, items: list[dict]) -> tuple[str, str]:
    # The country name comes from WorldPop's API: escape it, and keep it out
    # of every code block. Code blocks hold only the ISO3 code and asset keys,
    # which upstream.normalize checks against strict patterns.
    country = md_text(country)
    p = PRODUCTS[cid]
    years = sorted(it["properties"]["worldpop:year"] for it in items)
    rel_json = f"{cid}/{iso.lower()}/catalog.json"
    first = items[0]
    rows = ["| Year | Item | Files |", "|---|---|---|"]
    for it in items:
        rows.append(f"| {it['properties']['worldpop:year']} | [{it['id']}](./{it['id']}/{it['id']}.json) "
                    f"| {len(it['assets'])} |")
    readme = "\n".join([
        f"# {country} ({iso}): {p['short']}",
        "",
        nav_line(rel_json),
        "",
        f"WorldPop R2025A {p['short'].lower()} for {country}, {years[0]} to {years[-1]}. This "
        "subcatalog only groups the country's items; the data, license and limitations are in the "
        "[collection README](../README.md). Before you query, read this folder's "
        "[agent guide](AGENTS.md).",
        "",
        *rows,
        "",
        f"[{country} in the WorldPop STAC API]({API}/collections/{iso})",
    ])
    # A key every item of the country has, so the query returns no NULL.
    common = set.intersection(*(set(it["assets"]) for it in items))
    pool = common or set(first["assets"])
    key = min(pool, key=lambda k: (k != "data", k == "archive", k))
    marker = [] if common else ["<!-- nulls-ok -->"]
    agents = "\n".join([
        f"# Agent guide: {country} ({iso}), {p['short']}",
        "",
        "Do not crawl this folder. Filter the collection's index "
        + (f"(every item of this country has `{key}`):" if common else
           f"(the first item has `{key}`; some years lack it, so expect NULLs):"),
        "",
        *marker,
        "```sql",
        f"SELECT \"worldpop:year\" AS year, id, assets.{key}.href AS href",
        f"FROM read_parquet('{items_url(cid)}')",
        f"WHERE \"worldpop:iso3\" = '{iso}'",
        "ORDER BY year;",
        "```",
        "",
        "The collection [agent guide](../AGENTS.md) has the recipes and quirks.",
    ])
    return readme, agents


# ------------------------------------------------------------- root docs

def _collection_rows() -> list[str]:
    from build_catalog import COLLECTIONS
    rows = ["| Collection | What | Docs |", "|---|---|---|"]
    for cid in COLLECTIONS:
        m = collection_meta(cid)
        rows.append(f"| [{m['title']}]({BROWSE}{cid}/collection.json) | "
                    f"{_SHORT_WHAT[cid]} | [README](./{cid}/README.md) · [agent guide](./{cid}/AGENTS.md) |")
    return rows


_SHORT_WHAT = {
    "population-100m": "People per 100 m cell, per country and year",
    "population-1km": "People per 1 km cell, per country and year",
    "age-sex-100m": "People per 100 m cell by sex and age group",
    "age-sex-1km": "People per 1 km cell by sex and age group",
    "degree-of-urbanisation": "Urban centres, clusters and rural cells (1 km, Mollweide)",
    "global-population-1km": "World population per 1 km cell, as COGs hosted here",
    "age-sex-global-1km": "World age and sex structure per 1 km cell",
}


def root_readme(state: dict, report: dict) -> str:
    return "\n".join([
        "# WorldPop R2025A gridded population",
        "",
        nav_line("catalog.json"),
        "",
        "[WorldPop](https://www.worldpop.org), a research programme at the University of "
        "Southampton, estimates where people live. Its R2025A release (\"Global2\") covers "
        "\"242 countries globally, providing age and sex-structured annual estimates for the period "
        "2015-2030\" ([release statement](" + RELEASE_STATEMENT + ")). A grid like this answers questions "
        "such as how many children under five live in a district, which the "
        "[100 m age and sex README](./age-sex-100m/README.md#quickstart-children-under-five-in-one-district) "
        "works through.",
        "",
        "This catalog mirrors the release from WorldPop's own "
        f"[STAC API]({API}). Read the [agent guide](AGENTS.md) before you query.",
        "",
        "## Collections",
        "",
        *_collection_rows(),
        "",
        "Each country-based collection has one subcatalog per country and one item per year. "
        "Every collection has an `items.parquet` index; query that rather than crawling JSON.",
        "",
        "## Access",
        "",
        "WorldPop's rasters are linked where they are, on data.worldpop.org. That server does not "
        "support range reads or CORS, and the files are not cloud-optimized, so every file is a "
        "whole download. The global population mosaics are the exception: this mirror rewrote "
        "them as COGs on Source Cooperative.",
        "",
        "## Related",
        "",
        f"[worldpop-h3]({WORLDPOP_H3}), another registry catalog, aggregates WorldPop 2025 totals "
        "to H3 cells.",
        "",
        "## License",
        "",
        f"[CC BY 4.0]({LICENSE_URL}), from WorldPop. Each collection README gives the citation "
        "WorldPop asks for.",
    ])


def root_agents(state: dict, report: dict) -> str:
    dropped = len(report["dropped_assets"])
    empty = sorted(iso for iso in state["api"] if not state["items"].get(iso))
    in_table = [iso for iso in TABLE1_NOT_MODELLED if iso in empty]
    no_coll = [iso for iso in TABLE1_NOT_MODELLED if iso not in state["api"]]
    others = [iso for iso in empty if iso not in TABLE1_NOT_MODELLED]
    return "\n".join([
        "# Agent guide: WorldPop R2025A",
        "",
        "## Start here",
        "",
        "Pick a collection from the table in the [README](README.md), then query its "
        "`items.parquet` with DuckDB to get the file URLs. Each row is a STAC item: properties are "
        "columns (`worldpop:iso3`, `worldpop:year`, `datetime`), and `assets` is a struct with one "
        "field per file (`assets.data.href`, `assets.total_00.href`).",
        "",
        "```sql",
        "-- How many items each collection has",
        "SELECT collection, count(*) AS items",
        "FROM read_parquet([",
        *[f"  '{items_url(c)}'{',' if i < 6 else ''}" for i, c in enumerate(
            __import__("build_catalog").COLLECTIONS)],
        "], union_by_name = true)",
        "GROUP BY collection ORDER BY collection;",
        "```",
        "",
        "## Facts every collection shares",
        "",
        "- **Units.** A pixel is a count of people in the cell, float32. Nodata is -99999 (sea and "
        "outside the country). Degree of Urbanisation pixels are uint8 class codes.",
        "- **Reference date.** Each year's estimate is for 1 January (release statement).",
        "- **CRS.** EPSG:4326, cells of 1/1200 degree (100 m products) or 1/120 degree (1 km), "
        "84°N to 60°S. The Degree of Urbanisation is the exception (Mollweide). A cell's area "
        "shrinks with latitude: divide by cell area for density.",
        "- **Join keys.** `worldpop:iso3` (ISO 3166 alpha-3, WorldPop's STAC collection id) and "
        "`worldpop:year` join the country collections to each other.",
        "- **Access.** data.worldpop.org answers a Range request with the whole file and sends no "
        "CORS headers (checked by this mirror with curl, December 2026). GDAL's `/vsicurl/` fails "
        "on such files with \"Range downloading not supported by this server\": download them first. "
        "Only the `global-population-1km` COGs can be read in place.",
        "- **Checksums.** WorldPop's ETag is Apache's inode-size-mtime string, not a hash. This "
        "mirror downloaded the population and urbanisation files to record sha256 "
        "(`file:checksum`); the age and sex rasters carry `file:size` only.",
        "- **Missing files.** WorldPop's STAC lists some files that the server answers with 404; "
        f"this build dropped {dropped} such assets. The 404 list is in the sync state.",
        "- **Not modelled.** The release statement's Table 1 lists "
        f"{len(TABLE1_NOT_MODELLED)} territories WorldPop did not model (uninhabited or with "
        f"static totals). {len(in_table)} of them have an API collection with no items "
        f"({', '.join(in_table) or 'none'})"
        + (f"; {', '.join(no_coll)} have no API collection" if no_coll else "") + "."
        + (f" Other empty API collections: {', '.join(others)}." if others else ""),
        "",
        "## Use with care",
        "",
        "- WorldPop calls R2025A an \"alpha version\" that \"may change over the coming year\".",
        "- Years far from the census inputs carry more uncertainty, and WorldPop publishes no "
        "per-cell uncertainty layer for this release.",
        "- National totals are forced to the UN World Population Prospects 2024; if you need "
        "other national totals, WorldPop says to contact them (release statement).",
        "- Do not compare cells with WorldPop's older Global1 (2000-2020) data: the grids differ.",
        "",
        "## Provenance",
        "",
        f"Built by [{REPO}]({REPO}) from the STAC API and file server. `updated` is the last "
        "sync; the weekly sync compares each API collection's `last_modified` with the state it "
        "last built from and rebuilds only the countries that changed.",
    ])
