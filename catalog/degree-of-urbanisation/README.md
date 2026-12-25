# WorldPop Degree of Urbanisation, 1 km, by country (R2025A)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

Degree of Urbanisation classes per 1 km cell, per country and year from 2015 to 2030, computed by WorldPop from its R2025A population with the JRC's [GHS-DUG tool](https://human-settlement.emergency.copernicus.eu/tools.php) (v6.8), in the Mollweide projection. Each item has the GRID level 1 and level 2 rasters and two ZIPs of entities and statistics. The rasters stay on data.worldpop.org, which serves whole files only: it ignores HTTP Range requests and sends no CORS headers, so download a file before you read it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

The Degree of Urbanisation classifies 1 km cells by population density, size and contiguity. WorldPop ran the JRC's GHS-DUG tool (v6.8) on its R2025A population (API item description). Level 1 has three classes, level 2 has eight; their definitions are the GHSL's ([GHSL Data Package 2023](https://web.archive.org/web/20250328084615/https://human-settlement.emergency.copernicus.eu/documents/GHSL_Data_Package_2023.pdf), section 2.6.2):

| L2 | Class | L1 |
|---|---|---|
| 30 | Urban centre: contiguous cells of at least 1,500 inhabitants per km² and at least 50,000 inhabitants | 3, urban centre |
| 23 | Dense urban cluster: at least 1,500 per km², 5,000 to 50,000 inhabitants | 2, urban cluster |
| 22 | Semi-dense urban cluster: at least 900 per km² and 2,500 inhabitants, 2 km from a denser cluster | 2 |
| 21 | Suburban or peri-urban: other cells of an urban cluster | 2 |
| 13 | Rural cluster: at least 300 per km², 500 to 5,000 inhabitants | 1, rural |
| 12 | Low density rural: at least 50 per km² | 1 |
| 11 | Very low density rural: under 50 per km² | 1 |
| 10 | Water: over half permanent water, not populated nor built | 1 |

The collection has 239 country subcatalogs and 3,824 items. The `entities` ZIP holds the settlement entities as raster and vector files; `statistics` holds population per class (API asset descriptions).

## Quickstart

```sql
-- France's GRID L2 raster for each year
SELECT "worldpop:year" AS year, assets.grid_l2.href AS href
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/items.parquet')
WHERE "worldpop:iso3" = 'FRA' ORDER BY year;
```

## Known limitations

- WorldPop publishes the class codes but not their names; the names above are the GHSL's definitions for the same codes. The GHSL product page was unreachable when this catalog was built, so the citation is an archived copy.
- The rasters are in Mollweide (ESRI:54009) while every other product is in EPSG:4326.

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/overview.tif) | Degree of Urbanisation (GRID L2), 2025: global overview built by this mirror (RGBA COG) |
| Release statement | [PDF](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf) | How R2025A was made; limitations |
| Census sources | [XLSX](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/census/global2_census_data_sources_R2025A_v1.xlsx) | WorldPop's inputs per country |

## Map legend

The default style draws the overview. Degree of Urbanisation L2 classes, 2025:

| GRID L2 class | Colour |
|---|---|
| 30: Urban centre | `#E31A1C` |
| 23: Dense urban cluster | `#A6400B` |
| 22: Semi-dense urban cluster | `#D9A441` |
| 21: Suburban or peri-urban | `#FFEE58` |
| 13: Rural cluster | `#3B6E2E` |
| 12: Low density rural | `#A1C76A` |
| 11: Very low density rural | `#D7EBB0` |
| 10: Water | `#8EC2EE` |

The colours are this mirror's choice. The class names are the GHSL's (see the agent guide).

## Provenance

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/project/categories?id=3)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Zhang W., Tejedor-Garavito N., Nosatiuk B., Tatem A., Sorichetta A.. Degree of Urbanisation classes using WorldPop Global2 R2025A population data with the GHSL GHS-DUG tool. DEGURBA Project - Funded by European Commission. WorldPop - School of Geography and Environmental Science, University of Southampton 2026. DOI:10.5258/SOTON/WP00879
