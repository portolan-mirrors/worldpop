# WorldPop population counts, 100 m, by country (R2025A)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/population-100m/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

WorldPop's R2025A estimates of the number of people in each 3 arc-second cell (about 100 m at the equator), per country and per year from 2015 to 2030. One subcatalog per country, one item per year, each linking WorldPop's GeoTIFF in place. The rasters stay on data.worldpop.org, which serves whole files only: it ignores HTTP Range requests and sends no CORS headers, so download a file before you read it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

Each pixel holds WorldPop's estimate of the number of people living in that cell on 1 January of the item's year (the release statement: estimates are "constrained at the national level to the January 1st estimates" of the UN World Population Prospects 2024). WorldPop distributes census and official projection counts for administrative units onto the grid with a random forest dasymetric model, using covariates such as building footprints and settlement growth (release statement, "Inputs"). The years after the latest census are projections.

There are 241 country subcatalogs and 3,856 items (one per country and year). A country's items share one grid, so a pixel-by-pixel difference between two years is possible, but WorldPop warns that "comparisons between timepoints should be undertaken with care, especially at small area scales" (release statement).

## Quickstart

```sql
-- The 2025 file for Kenya, and its size
SELECT id, assets.data.href AS href, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/population-100m/items.parquet')
WHERE "worldpop:iso3" = 'KEN' AND "worldpop:year" = 2025;
```

## Known limitations

- The files are tiled GeoTIFFs, not COGs, on a server without range reads: a reader fetches the whole file (the largest, United States, is 1.5 GB per year).
- R2025A is an "alpha version" that "may change over the coming year" (release statement).
- The grid differs from WorldPop's older Global1 (2000-2020) grid, so cells do not line up across the two (release statement).

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/population-100m/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/population-100m/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/population-100m/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/population-100m/overview.tif) | Population per 1 km cell, 2025: global overview built by this mirror (RGBA COG) |
| Release statement | [PDF](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf) | How R2025A was made; limitations |
| Census sources | [XLSX](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/census/global2_census_data_sources_R2025A_v1.xlsx) | WorldPop's inputs per country |

## Map legend

The default style draws the overview. People per 1 km cell, 2025, in seven classes:

| People per 1 km cell | Colour |
|---|---|
| 0 to 1 | `#F3F0F7` |
| 1 to 10 | `#FDE7A9` |
| 10 to 50 | `#FDB863` |
| 50 to 250 | `#F07C4A` |
| 250 to 1000 | `#C8395A` |
| 1000 to 5000 | `#7A1F78` |
| 5000 and more | `#2D0A4A` |

The class breaks and colours are this mirror's choice, picked to separate empty land, villages, towns and cities.

## Provenance

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/geodata/listing?id=136)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A. 2025 Constrained estimates of 2015-2030 total number of people per grid square at a resolution of 3 arc (approximately 100m at the equator) R2025A version v1. Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). WorldPop - School of Geography and Environmental Science, University of Southampton. DOI:10.5258/SOTON/WP00839
