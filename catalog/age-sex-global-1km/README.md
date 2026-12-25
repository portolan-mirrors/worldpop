# WorldPop global age and sex mosaics, 1 km (R2025A)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

WorldPop's R2025A global age and sex mosaics at about 1 km: for each year from 2015 to 2030, 60 GeoTIFFs (male, female and total for 20 age groups) linked in place. These mosaics are on the WorldPop Hub but not in its STAC API. The rasters stay on data.worldpop.org, which serves whole files only: it ignores HTTP Range requests and sends no CORS headers, so download a file before you read it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

Each item is one year of the world's age and sex structure at 1 km: 60 global rasters (male, female and total for 20 age groups). The Hub lists these as "Global mosaics 2015-2030 (1km resolution) R2025A v1" (WorldPop Hub); WorldPop's STAC API does not have them, so this catalog adds them from the Hub's file lists.

## Quickstart

```sql
-- The two under-five bands for 2030
SELECT assets.total_00.href, assets.total_01.href
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/items.parquet')
WHERE "worldpop:year" = 2030;
```

## Known limitations

- Each band is a 280 MB tiled GeoTIFF that must be downloaded whole; there are no COG copies (about 265 GB for all years).
- No checksums: sizes come from HTTP HEAD requests.

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/overview.tif) | Children under five per 1 km cell, 2025: global overview built by this mirror (RGBA COG) |
| Release statement | [PDF](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf) | How R2025A was made; limitations |
| Census sources | [XLSX](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/census/global2_census_data_sources_R2025A_v1.xlsx) | WorldPop's inputs per country |

## Map legend

The default style draws the overview. Children under five per 1 km cell, 2025, in seven classes:

| Children under five per 1 km cell | Colour |
|---|---|
| 0 to 0.2 | `#EFF7F4` |
| 0.2 to 2 | `#C7E9C0` |
| 2 to 10 | `#7FCDBB` |
| 10 to 40 | `#41B6C4` |
| 40 to 150 | `#2C7FB8` |
| 150 to 600 | `#253494` |
| 600 and more | `#081D58` |

The class breaks and colours are this mirror's choice, picked to separate empty land, villages, towns and cities.

## Provenance

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/geodata/listing?id=138)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A.. 2025. The spatial distribution of population broken down by gender and age groupings in 2015-2030 at a resolution of 30 arc (approximately 1km at the equator) R2025A version v1. Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). WorldPop - School of Geography and Environmental Science, University of Southampton. DOI:10.5258/SOTON/WP00846
