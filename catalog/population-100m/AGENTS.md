# Agent guide: WorldPop population counts, 100 m, by country (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

`<iso3>/<item id>/<item id>.json`, one item per country and year, with one asset, `data`. Item ids are WorldPop's (`ken_pop_2025_CN_100m_R2025A_v1`).

## Recipes

```sql
-- WorldPop's per-file statistics, from the index (a national total needs the pixels):
SELECT "worldpop:iso3" AS iso3, "worldpop:year" AS year,
       assets.data.statistics.maximum AS max_people_per_cell
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/population-100m/items.parquet')
WHERE "worldpop:iso3" IN ('NGA', 'ETH') AND "worldpop:year" IN (2015, 2030)
ORDER BY iso3, year;
```

```bash
# Download one file and print its population total (Malta, 2020).
# The nodata cells (-99999) are masked, so the sum counts people only.
# The commands are chained: a failed download stops before the read.
# It printed 514526 when this mirror ran it in December 2026.
curl -fsS --retry 6 --retry-delay 15 -o mlt_2020.tif.part https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/2020/MLT/v1/100m/constrained/mlt_pop_2020_CN_100m_R2025A_v1.tif \
  && mv mlt_2020.tif.part mlt_2020.tif \
  && python -c "import rasterio; print(round(float(rasterio.open('mlt_2020.tif').read(1, masked=True).sum())))"
```

## Quirks

- `statistics` on the `data` asset are copied from WorldPop's STAC; the API marks some as computed from a sample (`stats:sample_factor` upstream).
- Cells over the sea and outside the country are nodata (-99999). A cell inside the country with no settlement is 0.
- The 100 m grid is 1/1200 degree in EPSG:4326, so a cell is about 93 m wide at the equator and narrower toward the poles: counts are per cell, not per km².

## Related collections

- [WorldPop population counts, 1 km, by country (R2025A)](../population-1km/AGENTS.md)
- [WorldPop age and sex structures, 100 m, by country (R2025A)](../age-sex-100m/AGENTS.md)
- [WorldPop global population mosaics, 1 km (R2025A), as COGs](../global-population-1km/AGENTS.md)
