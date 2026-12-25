# Agent guide: WorldPop population counts, 1 km, by country (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

Same layout as `population-100m`, with ids like `ken_pop_2025_CN_1km_R2025A_UA_v1`.

## Recipe: a national total from the 1 km file

```python
import tempfile, time, urllib.error, urllib.request, duckdb, rasterio

def download(url):
    # data.worldpop.org answers 503 when busy: wait and retry.
    for attempt in range(6):
        try:
            return urllib.request.urlopen(url, timeout=300).read()
        except urllib.error.HTTPError as err:
            if err.code != 503 or attempt == 5:
                raise
            time.sleep(15 * (attempt + 1))

items = "https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet"
href = duckdb.sql(f"""SELECT assets.data.href FROM read_parquet('{items}')
    WHERE "worldpop:iso3" = 'NPL' AND "worldpop:year" = 2025""").fetchall()[0][0]
with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
    tmp.write(download(href)); tmp.flush()
    with rasterio.open(tmp.name) as ds:
        print(f"Nepal 2025: {ds.read(1, masked=True).sum():,.0f} people")
```

## Quirks

- The 1 km and 100 m grids nest (ten 100 m cells per 1 km cell side), but the 1 km files' extent can be a little larger than the 100 m ones.
- 13 of the 3,856 items have no upstream statistics, so their `data` asset has none; the others carry WorldPop's `statistics`.

## Related collections

- [WorldPop population counts, 100 m, by country (R2025A)](../population-100m/AGENTS.md)
- [WorldPop age and sex structures, 1 km, by country (R2025A)](../age-sex-1km/AGENTS.md)
- [WorldPop global population mosaics, 1 km (R2025A), as COGs](../global-population-1km/AGENTS.md)
