# Agent guide: WorldPop age and sex structures, 100 m, by country (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

One item per country and year. Asset keys: `male_<age>`, `female_<age>`, `total_<age>` for ages `00`, `01`, `05`, `10` ... `90`, plus `total_female`, `total_male` and `archive`. WorldPop's own keys end in the year (`male_00_2025`); this catalog drops it so one key means the same band in every year.

## Recipes

The district recipe in the [README](README.md#quickstart-children-under-five-in-one-district) joins this index to geoBoundaries polygons. To list every band of one item:

```sql
SELECT unnest(map_keys(assets)) AS band
FROM (SELECT to_json(assets)::MAP(VARCHAR, JSON) AS assets
      FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/items.parquet')
      WHERE "worldpop:iso3" = 'RWA' AND "worldpop:year" = 2025);
```

## Quirks

- Of the 3,855 items, 64 have no `total_female` or `total_male` and 2 lack some age band (NRU, SMR): WorldPop's API does not list those files, or the server no longer has them ("Missing files" in the root agent guide). Check for NULL asset structs.
- `archive` repeats the bands in one ZIP; it is the cheapest way to fetch a whole item (one request), but it cannot be read in place.

## Related collections

- [WorldPop population counts, 100 m, by country (R2025A)](../population-100m/AGENTS.md)
- [WorldPop age and sex structures, 1 km, by country (R2025A)](../age-sex-1km/AGENTS.md)
