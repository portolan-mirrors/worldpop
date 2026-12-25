# WorldPop R2025A gridded population

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/catalog.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

[WorldPop](https://www.worldpop.org), a research programme at the University of Southampton, estimates where people live. Its R2025A release ("Global2") covers "242 countries globally, providing age and sex-structured annual estimates for the period 2015-2030" ([release statement](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf)). A grid like this answers questions such as how many children under five live in a district, which the [100 m age and sex README](./age-sex-100m/README.md#quickstart-children-under-five-in-one-district) works through.

This catalog mirrors the release from WorldPop's own [STAC API](https://api.stac.worldpop.org). Read the [agent guide](AGENTS.md) before you query.

## Collections

| Collection | What | Docs |
|---|---|---|
| [WorldPop population counts, 100 m, by country (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/population-100m/collection.json) | People per 100 m cell, per country and year | [README](./population-100m/README.md) · [agent guide](./population-100m/AGENTS.md) |
| [WorldPop population counts, 1 km, by country (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/population-1km/collection.json) | People per 1 km cell, per country and year | [README](./population-1km/README.md) · [agent guide](./population-1km/AGENTS.md) |
| [WorldPop age and sex structures, 100 m, by country (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/age-sex-100m/collection.json) | People per 100 m cell by sex and age group | [README](./age-sex-100m/README.md) · [agent guide](./age-sex-100m/AGENTS.md) |
| [WorldPop age and sex structures, 1 km, by country (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/age-sex-1km/collection.json) | People per 1 km cell by sex and age group | [README](./age-sex-1km/README.md) · [agent guide](./age-sex-1km/AGENTS.md) |
| [WorldPop Degree of Urbanisation, 1 km, by country (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/collection.json) | Urban centres, clusters and rural cells (1 km, Mollweide) | [README](./degree-of-urbanisation/README.md) · [agent guide](./degree-of-urbanisation/AGENTS.md) |
| [WorldPop global population mosaics, 1 km (R2025A), as COGs](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/global-population-1km/collection.json) | World population per 1 km cell, as COGs hosted here | [README](./global-population-1km/README.md) · [agent guide](./global-population-1km/AGENTS.md) |
| [WorldPop global age and sex mosaics, 1 km (R2025A)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/collection.json) | World age and sex structure per 1 km cell | [README](./age-sex-global-1km/README.md) · [agent guide](./age-sex-global-1km/AGENTS.md) |

Each country-based collection has one subcatalog per country and one item per year. Every collection has an `items.parquet` index; query that rather than crawling JSON.

## Access

WorldPop's rasters are linked where they are, on data.worldpop.org. That server does not support range reads or CORS, and the files are not cloud-optimized, so every file is a whole download. The global population mosaics are the exception: this mirror rewrote them as COGs on Source Cooperative.

## Related

[worldpop-h3](https://parquetry.geomermaids.com/worldpop/catalog/catalog.json), another registry catalog, aggregates WorldPop 2025 totals to H3 cells.

## License

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), from WorldPop. Each collection README gives the citation WorldPop asks for.
