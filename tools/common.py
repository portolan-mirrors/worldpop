"""Shared constants and helpers for the WorldPop mirror tooling.

Every fact about the five WorldPop products this catalog mirrors lives in
``PRODUCTS``: which upstream STAC items belong to it, its DOI and its
citation (copied from the WorldPop Hub REST records, ``hub.worldpop.org/rest/
data/pop`` and ``/rest/data/age_structures``). The global mosaic collection is
in ``GLOBAL``.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
WORK = ROOT / "work"
STATE = WORK / "state"
STATE_FILE = STATE / "state.json.gz"

SLUG = "worldpop"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"
PORTOLAN_SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"

API = "https://api.stac.worldpop.org"
DATA = "https://data.worldpop.org"
HUB = "https://hub.worldpop.org"
RELEASE = "R2025A"
RELEASE_STATEMENT = (f"{DATA}/repo/prj/Global_2015_2030/R2025A/doc/"
                     "Global2_Release_Statement_R2025A_v1.pdf")
CENSUS_SOURCES = (f"{DATA}/repo/prj/Global_2015_2030/R2025A/doc/census/"
                  "global2_census_data_sources_R2025A_v1.xlsx")
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LICENSE_TXT = f"{HUB}/data/licence.txt"
USER_AGENT = f"portolan-mirror/1.0 (+{REPO})"
YEARS = list(range(2015, 2031))

AUTHORS = ("Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., "
           "Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., "
           "Sorichetta A.")
FUNDING = ("Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation "
           "(INV-045237). WorldPop - School of Geography and Environmental Science, University "
           "of Southampton.")

# key: collection id. match: (project, resolution) of the upstream items.
PRODUCTS = {
    "population-100m": {
        "match": ("Population", "100m"),
        "title": "WorldPop population counts, 100 m, by country (R2025A)",
        "short": "Population counts, 100 m",
        "doi": "10.5258/SOTON/WP00839",
        "hub": f"{HUB}/geodata/listing?id=136",
        "citation": (f"{AUTHORS} 2025 Constrained estimates of 2015-2030 total number of "
                     "people per grid square at a resolution of 3 arc (approximately 100m at "
                     f"the equator) R2025A version v1. {FUNDING} DOI:10.5258/SOTON/WP00839"),
        "res": "3 arc-seconds (about 100 m at the equator)",
        "hashed": True,
    },
    "population-1km": {
        "match": ("Population", "1km"),
        "title": "WorldPop population counts, 1 km, by country (R2025A)",
        "short": "Population counts, 1 km",
        "doi": "10.5258/SOTON/WP00840",
        "hub": f"{HUB}/geodata/listing?id=137",
        "citation": (f"{AUTHORS} 2025 Constrained estimates of 2015-2030 total number of "
                     "people per grid square at a resolution of 30 arc (approximately 1km at "
                     f"the equator) R2025A version v1. {FUNDING} DOI:10.5258/SOTON/WP00840"),
        "res": "30 arc-seconds (about 1 km at the equator)",
        "hashed": True,
    },
    "age-sex-100m": {
        "match": ("Age and Sex Structures", "100m"),
        "title": "WorldPop age and sex structures, 100 m, by country (R2025A)",
        "short": "Age and sex structures, 100 m",
        "doi": "10.5258/SOTON/WP00841",
        "hub": f"{HUB}/geodata/listing?id=139",
        "citation": (f"{AUTHORS} 2025 Estimates of 2015-2030 total number of people per grid "
                     "square broken down by gender and age groupings at a resolution of 3 arc "
                     "(approximately 100m at the equator) R2025A version v1. "
                     f"{FUNDING} DOI:10.5258/SOTON/WP00841"),
        "res": "3 arc-seconds (about 100 m at the equator)",
        "hashed": False,
    },
    "age-sex-1km": {
        "match": ("Age and Sex Structures", "1km"),
        "title": "WorldPop age and sex structures, 1 km, by country (R2025A)",
        "short": "Age and sex structures, 1 km",
        "doi": "10.5258/SOTON/WP00842",
        "hub": f"{HUB}/geodata/listing?id=140",
        "citation": (f"{AUTHORS} 2025 Estimates of 2015-2030 total number of people per grid "
                     "square broken down by gender and age groupings at a resolution of 30 arc "
                     "(approximately 1km at the equator) R2025A version v1. "
                     f"{FUNDING} DOI:10.5258/SOTON/WP00842"),
        "res": "30 arc-seconds (about 1 km at the equator)",
        "hashed": False,
    },
    "degree-of-urbanisation": {
        "match": ("Degree of Urbanisation", None),
        "title": "WorldPop Degree of Urbanisation, 1 km, by country (R2025A)",
        "short": "Degree of Urbanisation, 1 km",
        "doi": "10.5258/SOTON/WP00879",
        "hub": f"{HUB}/project/categories?id=3",
        "citation": None,  # filled from the items' own citation by upstream.normalize
        "res": "1 km, in the Mollweide equal-area projection (ESRI:54009)",
        "hashed": True,
    },
}

GLOBAL = {
    "id": "global-population-1km",
    "title": "WorldPop global population mosaics, 1 km (R2025A), as COGs",
    "short": "Global population mosaics, 1 km",
    "doi": "10.5258/SOTON/WP00845",
    "hub": f"{HUB}/geodata/listing?id=135",
    "citation": (f"{AUTHORS} 2025. The spatial distribution of population in 2015-2030 at a "
                 "resolution of 30 arc (approximately 1km at the equator) R2025A version v1. "
                 f"{FUNDING} DOI:10.5258/SOTON/WP00845"),
    "source": DATA + "/GIS/Population/Global_2015_2030/R2025A/{year}/0_Mosaicked/v1/1km_ua/"
              "constrained/global_pop_{year}_CN_1km_R2025A_UA_v1.tif",
}


def product_of(project: str | None, resolution: str | None) -> str | None:
    for cid, p in PRODUCTS.items():
        if p["match"] == (project, resolution):
            return cid
    return None


def multihash(sha256_hex: str) -> str:
    return "1220" + sha256_hex


def sha256_file(path: Path) -> str:
    d = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            d.update(chunk)
    return d.hexdigest()


def write_json(path: Path, data, indent: int | None = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=False) + "\n")
    tmp.replace(path)


def load_state(path: Path = STATE_FILE) -> dict:
    with gzip.open(path, "rt") as f:
        return json.load(f)


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    """Write the state deterministically (sorted keys, fixed gzip mtime)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    tmp = path.with_suffix(".tmp")
    with open(tmp, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0) as gz:
        gz.write(raw)
    tmp.replace(path)
