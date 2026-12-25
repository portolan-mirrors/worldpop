# WorldPop global population mosaics, 1 km (R2025A), as COGs

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/global-population-1km/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

WorldPop's R2025A global population mosaics at about 1 km, one per year from 2015 to 2030, rewritten by this mirror as cloud-optimized GeoTIFFs hosted on Source Cooperative with CORS and range reads, so you can read a window without downloading an original of about 290 MB. Each item also links WorldPop's original file while the server has it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

One item per year: the whole world's population per 30 arc-second cell, 84°N to 60°S (the release statement: the mastergrid covers "all major landmasses between 84°N and 60°S"). This is the only product in the catalog that is cloud-native: the COGs are on Source Cooperative with range reads and CORS, so GDAL, rasterio, QGIS or a browser can read a window of them directly.

## Quickstart

```python
# People within the Kampala bounding box in 2025, read over HTTP without a download.
import rasterio
from rasterio.windows import from_bounds
url = "https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/global_pop_2025_CN_1km_R2025A_UA_v1/global_pop_2025_CN_1km_R2025A_UA_v1.tif"
with rasterio.open(url) as ds:
    win = from_bounds(32.45, 0.20, 32.75, 0.45, ds.transform)
    block = ds.read(1, window=win, masked=True)
print(f"{block.sum():,.0f} people")
```

## Known limitations

- The internal overviews average the per-cell counts. Sum full-resolution pixels for totals.
- WorldPop also serves a `1km/` mosaic beside the `1km_ua/` one. The Hub lists only `1km_ua`, so only that one is converted here.

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/overview.tif) | Population per 1 km cell, 2025: global overview built by this mirror (RGBA COG) |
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

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/geodata/listing?id=135)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A. 2025. The spatial distribution of population in 2015-2030 at a resolution of 30 arc (approximately 1km at the equator) R2025A version v1. Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). WorldPop - School of Geography and Environmental Science, University of Southampton. DOI:10.5258/SOTON/WP00845
