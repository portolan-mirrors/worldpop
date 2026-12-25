# Agent guide: WorldPop Degree of Urbanisation, 1 km, by country (R2025A)

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

One item per country and year with `grid_l1`, `grid_l2` (uint8 GeoTIFFs), `entities` and `statistics` (ZIPs). Item ids are `<ISO3>_DUG_<year>`.

## CRS

Mollweide equal-area (ESRI:54009), 1,000 m cells. `proj:transform` is in metres. Reproject with nearest-neighbour only: the values are class codes.

## Recipe

```python
# Share of Kenya's 1 km cells per L2 class, 2025.
import tempfile, time, urllib.error, urllib.request, duckdb, numpy as np, rasterio

def download(url):
    # data.worldpop.org answers 503 when busy: wait and retry.
    for attempt in range(6):
        try:
            return urllib.request.urlopen(url, timeout=300).read()
        except urllib.error.HTTPError as err:
            if err.code != 503 or attempt == 5:
                raise
            time.sleep(15 * (attempt + 1))

items = "https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/items.parquet"
href = duckdb.sql(f"""SELECT assets.grid_l2.href FROM read_parquet('{items}')
    WHERE "worldpop:iso3" = 'KEN' AND "worldpop:year" = 2025""").fetchall()[0][0]
with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
    tmp.write(download(href)); tmp.flush()
    with rasterio.open(tmp.name) as ds:
        a = ds.read(1, masked=True).compressed()
codes, counts = np.unique(a, return_counts=True)
print(dict(zip(codes.tolist(), (counts / counts.sum()).round(3).tolist())))
```

## Quirks

- The class definitions are cited from the [GHSL Data Package 2023](https://web.archive.org/web/20250328084615/https://human-settlement.emergency.copernicus.eu/documents/GHSL_Data_Package_2023.pdf); WorldPop's items only list the codes.
- The API's statistics on these items (min, max, mean of class codes) are not meaningful for categories and are not carried over.

## Related collections

- [WorldPop population counts, 1 km, by country (R2025A)](../population-1km/AGENTS.md)
