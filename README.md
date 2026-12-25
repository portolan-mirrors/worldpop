# WorldPop R2025A: a Portolan mirror

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/catalog.json) · [Published catalog](https://data.source.coop/portolan-mirrors/worldpop/catalog.json) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues)

This repository builds and maintains a [Portolan](https://www.portolan-sdi.org/) catalog of
[WorldPop](https://www.worldpop.org)'s R2025A Global2 gridded population: people per 100 m and
1 km cell, by sex and age group, and Degree of Urbanisation classes, for every year from 2015 to
2030 and every country WorldPop modelled. Tracking issue:
[portolan-data#147](https://github.com/portolan-sdi/portolan-data/issues/147).

The catalog is built from WorldPop's own [STAC API](https://api.stac.worldpop.org) and links
WorldPop's GeoTIFFs where they are, on data.worldpop.org. That server serves whole files only (no
range reads, no CORS), and the files are not COGs, so this mirror adds:

- one subcatalog per country and an `items.parquet` (stac-geoparquet) index per collection;
- COG copies of the 16 global 1 km population mosaics, hosted on Source Cooperative;
- the global age and sex mosaics, which the WorldPop Hub lists but the STAC API does not;
- three global overview COGs, styles and thumbnails;
- file sizes for every file, and sha256 checksums for the population and urbanisation files.

The data is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) from WorldPop, University of
Southampton. Cite it as each collection's README says.

## Collections

| Collection | What |
|---|---|
| `population-100m` | People per 100 m cell, per country and year |
| `population-1km` | People per 1 km cell, per country and year |
| `age-sex-100m` | People per 100 m cell by sex and age group |
| `age-sex-1km` | People per 1 km cell by sex and age group |
| `degree-of-urbanisation` | GHS-DUG classes per 1 km cell (Mollweide) |
| `global-population-1km` | World population per 1 km cell, as COGs hosted here |
| `age-sex-global-1km` | World age and sex structure per 1 km cell |

## Children under five in one district

The issue asked for a query that reads the under-five count of one district in 2025. The
[age-sex-100m README](catalog/age-sex-100m/README.md#quickstart-children-under-five-in-one-district)
has the script: DuckDB finds the two under-five rasters in `items.parquet`, and rasterio sums them
inside a geoBoundaries polygon.

## How this mirror stays current

`.github/workflows/sync.yml` runs `tools/sync.py` every Monday, with no person in the loop:

1. It fetches the published state (`sync/state.json.gz`) and one page of the STAC API,
   `/collections`, which gives every country's `last_modified`.
2. A country whose `last_modified` moved is re-harvested, and its files are checked with HEAD.
   Changed population and urbanisation files are re-hashed by download, up to 20 GB a run.
3. It checks the 16 global population mosaics with HEAD and re-converts any that changed, and
   reads the Hub's list of global age and sex files.
4. If anything changed, it rebuilds the overviews whose 2025 input changed, regenerates the tree,
   runs the gates, publishes the catalog and then the state, and commits the tracked files in a
   second job without cloud credentials. A week with no change publishes nothing.
5. A run that would remove something the mirror has (a country, a country's product and year,
   a Hub band, whether unlisted or no longer served) stops before anything changes and opens the
   failure issue; a person checks it and reruns the workflow with `accept_changes` set to the
   digest the log prints, which applies exactly that list. An item or band listed twice also
   stops the run, and needs a code change: it cannot be accepted.
6. A new WorldPop release folder, or files in the R2025A `global/` folders (empty when this mirror
   was built), opens an issue for a person to review. New products are never added on their own.

It publishes with the portolan-mirrors OIDC role, so the repository holds no secrets.
`.github/workflows/publish.yml` republishes main after each merge, and
`.github/workflows/docs-check.yml` runs the documented queries every week.

## Working on it

See [AGENTS.md](AGENTS.md) for the layout, the state, the gates and how to publish by hand.

From a clean checkout, the tree is rebuilt from the published state. That
state names the global COGs and overviews but does not download them, so run
the gates with `CI_LIGHT=1`, as CI does (it exempts data hrefs from the link
check):

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt 'rashid>=0.5.2,<0.6.0' pyflakes
npm install --global stac-node-validator@2.0.0
python tools/build_catalog.py --from-published   # rebuild the tree
CI_LIGHT=1 python tests/run_all.py               # gates
python tools/sync.py --from-published --dry-run  # what the next sync would do
```

The full local checks (link check on every file, preflight on the COGs and
overviews) need a tree built by `tools/sync.py`, which writes those files.
