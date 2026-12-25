# WorldPop population counts, 1 km, by country (R2025A)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/population-1km/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

WorldPop's R2025A population counts aggregated to 30 arc-second cells (about 1 km), per country and per year from 2015 to 2030: the same estimates as the 100 m product in files about a hundredth the size. The rasters stay on data.worldpop.org, which serves whole files only: it ignores HTTP Range requests and sends no CORS headers, so download a file before you read it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

People per 30 arc-second cell on 1 January of each year, per country. WorldPop's Hub lists this product as "Individual countries 2015-2030 (1km resolution) R2025A v1" (WorldPop Hub). The 1 km files are small (kilobytes to tens of MB), which makes this the practical choice for national and regional maps. The collection has 241 country subcatalogs and 3,856 items.

## Quickstart

```sql
-- Countries ranked by the size of their 2030 file
SELECT "worldpop:iso3" AS iso3, assets.data."file:size" AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet')
WHERE "worldpop:year" = 2030
ORDER BY bytes DESC LIMIT 5;
```

## Known limitations

- The file names end in `_UA` and sit in `1km_ua/` folders. WorldPop's release statement does not define `UA`; the Hub lists these files as the 1 km product without a qualifier.
- WorldPop's STAC items label this product's resolution "3 arc", which is the 100 m value; the pixel size in `proj:transform` (1/120 degree) is the right one.

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/population-1km/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/population-1km/overview.tif) | Population per 1 km cell, 2025: global overview built by this mirror (RGBA COG) |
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

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/geodata/listing?id=137)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A. 2025 Constrained estimates of 2015-2030 total number of people per grid square at a resolution of 30 arc (approximately 1km at the equator) R2025A version v1. Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). WorldPop - School of Geography and Environmental Science, University of Southampton. DOI:10.5258/SOTON/WP00840
