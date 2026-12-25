# Agent guide: WorldPop R2025A

## Start here

Pick a collection from the table in the [README](README.md), then query its `items.parquet` with DuckDB to get the file URLs. Each row is a STAC item: properties are columns (`worldpop:iso3`, `worldpop:year`, `datetime`), and `assets` is a struct with one field per file (`assets.data.href`, `assets.total_00.href`).

```sql
-- How many items each collection has
SELECT collection, count(*) AS items
FROM read_parquet([
  'https://data.source.coop/portolan-mirrors/worldpop/population-100m/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/population-1km/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/age-sex-1km/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/degree-of-urbanisation/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/global-population-1km/items.parquet',
  'https://data.source.coop/portolan-mirrors/worldpop/age-sex-global-1km/items.parquet'
], union_by_name = true)
GROUP BY collection ORDER BY collection;
```

## Facts every collection shares

- **Units.** A pixel is a count of people in the cell, float32. Nodata is -99999 (sea and outside the country). Degree of Urbanisation pixels are uint8 class codes.
- **Reference date.** Each year's estimate is for 1 January (release statement).
- **CRS.** EPSG:4326, cells of 1/1200 degree (100 m products) or 1/120 degree (1 km), 84°N to 60°S. The Degree of Urbanisation is the exception (Mollweide). A cell's area shrinks with latitude: divide by cell area for density.
- **Join keys.** `worldpop:iso3` (ISO 3166 alpha-3, WorldPop's STAC collection id) and `worldpop:year` join the country collections to each other.
- **Access.** data.worldpop.org answers a Range request with the whole file and sends no CORS headers (checked by this mirror with curl, December 2026). GDAL's `/vsicurl/` fails on such files with "Range downloading not supported by this server": download them first. Only the `global-population-1km` COGs can be read in place.
- **Checksums.** WorldPop's ETag is Apache's inode-size-mtime string, not a hash. This mirror downloaded the population and urbanisation files to record sha256 (`file:checksum`); the age and sex rasters carry `file:size` only.
- **Missing files.** WorldPop's STAC lists some files that the server answers with 404; this build dropped 0 such assets. The 404 list is in the sync state.
- **Not modelled.** The release statement's Table 1 lists 9 territories WorldPop did not model (uninhabited or with static totals). 7 of them have an API collection with no items (ATF, BVT, HMD, IOT, SGS, UMI, VAT); CPT, SPR have no API collection.

## Use with care

- WorldPop calls R2025A an "alpha version" that "may change over the coming year".
- Years far from the census inputs carry more uncertainty, and WorldPop publishes no per-cell uncertainty layer for this release.
- National totals are forced to the UN World Population Prospects 2024; if you need other national totals, WorldPop says to contact them (release statement).
- Do not compare cells with WorldPop's older Global1 (2000-2020) data: the grids differ.

## Provenance

Built by [https://github.com/portolan-mirrors/worldpop](https://github.com/portolan-mirrors/worldpop) from the STAC API and file server. `updated` is the last sync; the weekly sync compares each API collection's `last_modified` with the state it last built from and rebuilds only the countries that changed.
