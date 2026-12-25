# Agent guide: WorldPop global age and sex mosaics, 1 km (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

`<item id>/<item id>.json`, one per year, ids `global_agesex_<year>_CN_1km_R2025A_UA_v1`. Asset keys follow the country collections (`male_00` ... `total_90`).

## Recipe

```sql
-- Bytes to download for one full year of bands
SELECT "worldpop:year" AS year,
       list_sum([CAST(v->>'$."file:size"' AS BIGINT)
                 FOR v IN map_values(to_json(assets)::MAP(VARCHAR, JSON))]) AS bytes
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/items.parquet')
ORDER BY year LIMIT 3;
```

## Quirks

- The Hub record lists the files; this mirror checks each with HTTP HEAD and drops any that the server does not have.

## Related collections

- [WorldPop age and sex structures, 1 km, by country (R2025A)](../age-sex-1km/AGENTS.md)
- [WorldPop global population mosaics, 1 km (R2025A), as COGs](../global-population-1km/AGENTS.md)
