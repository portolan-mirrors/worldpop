# WorldPop age and sex structures, 100 m, by country (R2025A)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/worldpop/age-sex-100m/collection.json) · [Source repository](https://github.com/portolan-mirrors/worldpop) · [Report a problem](https://github.com/portolan-mirrors/worldpop/issues) · [Hosting repository](https://source.coop/portolan-mirrors/worldpop)

WorldPop's R2025A estimates of people per 100 m cell by sex and by age group (under 1, 1 to 4, then five-year groups up to 90 and over), per country and year from 2015 to 2030: 60 to 62 GeoTIFFs per item. The archive is about 9 TB, so files carry their size but no checksum. The rasters stay on data.worldpop.org, which serves whole files only: it ignores HTTP Range requests and sends no CORS headers, so download a file before you read it.

Read the [agent guide](AGENTS.md) before you query.

## What the data shows

Each item is one country and year. Its assets are one raster per sex (`male_`, `female_`, `total_`) and age group, keyed by the group's lower bound: `00` is 0 to 12 months, `01` is 1 to 4 years, `05` is 5 to 9, and so on to `90`, 90 years and over (release statement, "File Descriptions"). Most 100 m items also have `total_female` and `total_male`, all ages of one sex, and `archive`, a ZIP of every band.

The number of children under five is `total_00` plus `total_01`. The collection has 241 country subcatalogs and 3,855 items.

## Quickstart: children under five in one district

```python
# Children under five (total, ages 0-12 months plus 1-4 years) in Gasabo district,
# Rwanda, in 2025, from the 100 m age and sex rasters.
import json, tempfile, time, urllib.error, urllib.request
import duckdb, rasterio, rasterio.mask

def download(url):
    # data.worldpop.org answers 503 when busy: wait and retry.
    for attempt in range(6):
        try:
            return urllib.request.urlopen(url, timeout=300).read()
        except urllib.error.HTTPError as err:
            if err.code != 503 or attempt == 5:
                raise
            time.sleep(15 * (attempt + 1))

items = "https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/items.parquet"
hrefs = duckdb.sql(f"""
    SELECT assets.total_00.href, assets.total_01.href
    FROM read_parquet('{items}')
    WHERE "worldpop:iso3" = 'RWA' AND "worldpop:year" = 2025
""").fetchall()[0]

# geoBoundaries ADM2 (gbOpen, CC BY 4.0) for the district polygon.
adm2 = json.load(urllib.request.urlopen(
    "https://github.com/wmgeolab/geoBoundaries/raw/main/releaseData/gbOpen/RWA/ADM2/"
    "geoBoundaries-RWA-ADM2.geojson"))
shape = next(f["geometry"] for f in adm2["features"] if f["properties"]["shapeName"] == "Gasabo")

total = 0.0
for href in hrefs:
    # data.worldpop.org ignores Range requests: download each file whole.
    with tempfile.NamedTemporaryFile(suffix=".tif") as tmp:
        tmp.write(download(href)); tmp.flush()
        with rasterio.open(tmp.name) as ds:
            band, _ = rasterio.mask.mask(ds, [shape], crop=True, filled=False)
            total += float(band.sum())
print(f"Gasabo, 2025, under five: {total:,.0f}")
```

The script downloads 20 MB (two bands) for Rwanda. The largest band of the collection is 1,390 MB. When this mirror ran it in December 2026, it printed `Gasabo, 2025, under five: 132,506`.

## Known limitations

- About 9 TB of rasters: this mirror did not download them, so assets carry the size from an HTTP HEAD request and no checksum.
- WorldPop's STAC asset titles name the second group "1-5 years" and the third "5-10 years". The release statement defines them as 1 to 4 and 5 to 9 years; this catalog's titles follow the release statement.
- WorldPop's STAC description of these items says "30 arc (approximately 1km)"; the pixels are 3 arc-seconds.

## Files

| Asset | Where | What |
|---|---|---|
| `items.parquet` | [https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/items.parquet](https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/items.parquet) | stac-geoparquet index, one row per item |
| `overview.tif` | [https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/overview.tif](https://data.source.coop/portolan-mirrors/worldpop/age-sex-100m/overview.tif) | Children under five per 1 km cell, 2025: global overview built by this mirror (RGBA COG) |
| Release statement | [PDF](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/Global2_Release_Statement_R2025A_v1.pdf) | How R2025A was made; limitations |
| Census sources | [XLSX](https://data.worldpop.org/repo/prj/Global_2015_2030/R2025A/doc/census/global2_census_data_sources_R2025A_v1.xlsx) | WorldPop's inputs per country |

## Map legend

The default style draws the overview. Children under five per 1 km cell, 2025, in seven classes:

| Children under five per 1 km cell | Colour |
|---|---|
| 0 to 0.2 | `#EFF7F4` |
| 0.2 to 2 | `#C7E9C0` |
| 2 to 10 | `#7FCDBB` |
| 10 to 40 | `#41B6C4` |
| 40 to 150 | `#2C7FB8` |
| 150 to 600 | `#253494` |
| 600 and more | `#081D58` |

The class breaks and colours are this mirror's choice, picked to separate empty land, villages, towns and cities.

## Provenance

Producer: WorldPop, University of Southampton ([product page](https://hub.worldpop.org/geodata/listing?id=139)). Harvested from the [WorldPop STAC API](https://api.stac.worldpop.org) and data.worldpop.org by [this repository](https://github.com/portolan-mirrors/worldpop); the sync re-reads the API every week (see the [repository README](https://github.com/portolan-mirrors/worldpop#how-this-mirror-stays-current)). The time of the last sync is `updated` in collection.json; `worldpop:source_updated` is the newest `last_modified` the API reports.

## License and citation

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). WorldPop states that all its datasets use this license ([licence.txt](https://hub.worldpop.org/data/licence.txt)). Cite the dataset as WorldPop asks on its Hub record:

> Bondarenko M., Priyatikanto R., Tejedor-Garavito N., Zhang W., McKeen T., Cunningham A., Woods T., Hilton J., Cihan D., Nosatiuk B., Brinkhoff T., Tatem A., Sorichetta A. 2025 Estimates of 2015-2030 total number of people per grid square broken down by gender and age groupings at a resolution of 3 arc (approximately 100m at the equator) R2025A version v1. Global Demographic Data Project - Funded by The Bill and Melinda Gates Foundation (INV-045237). WorldPop - School of Geography and Environmental Science, University of Southampton. DOI:10.5258/SOTON/WP00841
