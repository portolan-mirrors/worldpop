# Agent guide: WorldPop global population mosaics, 1 km (R2025A), as COGs

Shared facts (access limits, units, nodata, the item index schema) are in the [catalog agent guide](../AGENTS.md). This guide covers what is specific to this collection.

## Layout

`<item id>/<item id>.json` and the COG beside it, one per year. Each item has `data` (the COG, hosted here) and, while data.worldpop.org still serves it, `source` (WorldPop's original, with its sha256).

## Recipes

```bash
# GDAL reads the COG in place; this prints the size and a block summary.
gdalinfo /vsicurl/https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/global_pop_2020_CN_1km_R2025A_UA_v1/global_pop_2020_CN_1km_R2025A_UA_v1.tif | head -20
```

```python
# Change in people around Lagos between 2015 and 2030, from two COGs.
import rasterio
from rasterio.windows import from_bounds
base = "https://data.source.coop/portolan-mirrors/worldpop/global-population-1km"
tot = {}
for y in (2015, 2030):
    name = f"global_pop_{y}_CN_1km_R2025A_UA_v1"
    with rasterio.open(f"{base}/{name}/{name}.tif") as ds:
        w = from_bounds(3.0, 6.3, 3.7, 6.8, ds.transform)
        tot[y] = float(ds.read(1, window=w, masked=True).sum())
print({y: f"{v:,.0f}" for y, v in tot.items()})
```

## Quirks

- The COGs keep WorldPop's grid exactly (origin -180, 84; 1/120 degree); only the tiling, compression and overviews change. `source` and `data` hold the same values.

## Related collections

- [WorldPop population counts, 1 km, by country (R2025A)](../population-1km/AGENTS.md)
- [WorldPop global age and sex mosaics, 1 km (R2025A)](../age-sex-global-1km/AGENTS.md)
