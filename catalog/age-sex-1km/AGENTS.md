# Agent guide: WorldPop age and sex structures, 1 km, by country (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

As `age-sex-100m`, without `total_female` and `total_male`.

## Recipe: under-five share of the population, by country

Join this collection to `population-1km` on `worldpop:iso3` and `worldpop:year`, then read the three rasters of a country:

```sql
SELECT a."worldpop:iso3" AS iso3, p.assets.data.href AS population,
       a.assets.total_00.href AS under_1, a.assets.total_01.href AS age_1_4
FROM read_parquet('https://data.source.coop/portolan-mirrors/worldpop/age-sex-1km/items.parquet') a
JOIN read_parquet('https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet') p
  USING ("worldpop:iso3", "worldpop:year")
WHERE "worldpop:year" = 2025 AND "worldpop:iso3" IN ('NER', 'JPN');
```

## Quirks

- The sum of the 20 total bands of a cell equals that cell in `population-1km` only up to rounding; WorldPop does not state that the two are forced to agree.

## Related collections

- [WorldPop population counts, 1 km, by country (R2025A)](../population-1km/AGENTS.md)
- [WorldPop age and sex structures, 100 m, by country (R2025A)](../age-sex-100m/AGENTS.md)
- [WorldPop global age and sex mosaics, 1 km (R2025A)](../age-sex-global-1km/AGENTS.md)
