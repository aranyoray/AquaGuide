# AquaGuide — Data Sources & Access Guide

Concrete access instructions and example requests for every dataset in
[`../data/datasets_catalog.csv`](../data/datasets_catalog.csv). URLs and file
vintages (year folders, "latest" filenames) change over time — treat the examples
as templates and verify the current path before bulk ingestion.

---

## 1. Sentinel-2 / NDWI (satellite)

**Recommended for the time series:** Sentinel Hub **Statistical API** — it returns
aggregate numbers (mean, stdev, percentiles) per AOI per time interval, so you get
the "4–5 numbers per water body" without downloading rasters.

Evalscript (NDWI + MNDWI, cloud-masked via SCL):

```javascript
//VERSION=3
function setup() {
  return {
    input: [{ bands: ["B03", "B08", "B11", "SCL", "dataMask"] }],
    output: [
      { id: "ndwi",  bands: 1, sampleType: "FLOAT32" },
      { id: "mndwi", bands: 1, sampleType: "FLOAT32" },
      { id: "dataMask", bands: 1 }
    ]
  };
}
function evaluatePixel(s) {
  // Mask clouds/shadows/snow using the scene classification layer
  const cloudy = [3, 8, 9, 10, 11].includes(s.SCL);
  const valid = s.dataMask === 1 && !cloudy ? 1 : 0;
  const ndwi  = (s.B03 - s.B08) / (s.B03 + s.B08);
  const mndwi = (s.B03 - s.B11) / (s.B03 + s.B11);
  return { ndwi: [ndwi], mndwi: [mndwi], dataMask: [valid] };
}
```

POST it to `https://services.sentinel-hub.com/api/v1/statistics` with an OAuth
bearer token, an `aggregation` interval (e.g. monthly: `"P1M"`), and the
water-body polygon as the AOI. Define AOIs from **JRC Global Surface Water** or
local water-body polygons.

**Free alternatives:** Copernicus Data Space Ecosystem (same Process/Statistical
API, free account) for historical backfill; or Earth Search STAC + COGs on AWS
(`https://earth-search.aws.element84.com/v1`) read directly with
`rasterio`/`stackstac` for large-scale processing.

---

## 2. Water Quality Portal — in-situ BOD / pH / turbidity / hardness

Base: `https://www.waterqualitydata.us/data/{Result|Station}/search`

Example — all pH results in California, 2021–2025, as CSV:

```
https://www.waterqualitydata.us/data/Result/search?statecode=US:06&characteristicName=pH&startDateLo=01-01-2021&startDateHi=12-31-2025&mimeType=csv&zip=no
```

Key query parameters:

| Param | Meaning | Example |
|-------|---------|---------|
| `statecode` | FIPS state | `US:06` (CA) |
| `countycode` | FIPS county | `US:06:037` |
| `bBox` | bounding box (W,S,E,N) | `-118.6,33.7,-118.1,34.3` |
| `characteristicName` | parameter (repeatable) | `pH`, `Turbidity`, `Biochemical oxygen demand, standard conditions`, `Hardness, Ca, Mg` |
| `startDateLo` / `startDateHi` | date range (**MM-DD-YYYY**) | `01-01-2021` |
| `siteType` | water-body type | `Stream`, `Lake, Reservoir, Impoundment` |
| `mimeType` | output | `csv`, `tsv`, `xlsx` |

**Big pulls:** chunk by state → county → year to stay within service limits, and
cache to local Parquet. Join `Result` to `Station` on
`MonitoringLocationIdentifier` to get `LatitudeMeasure`/`LongitudeMeasure`.

Exact target characteristic names are in
[`../data/target_characteristics.csv`](../data/target_characteristics.csv).

---

## 3. USGS NWIS (high-frequency series)

`https://waterservices.usgs.gov/nwis/dv/` (daily values) or `/iv/` (instantaneous).
Useful parameter codes: pH `00400`, turbidity `63680`, hardness `00900`,
specific conductance `00095`.

```
https://waterservices.usgs.gov/nwis/dv/?format=rdb&stateCd=ca&parameterCd=00400&startDT=2021-01-01&endDT=2025-12-31
```

The R/Python `dataRetrieval` package wraps both WQP and NWIS and is the easiest way
to pull these programmatically.

---

## 4. EPA ECHO / SDWIS — drinking water (ZIP-level)

Bulk download (multiple CSV tables, zipped):

```
https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip
```

Key tables and how we use them:

| Table | Key columns | Use |
|-------|-------------|-----|
| `SDWA_PUB_WATER_SYSTEMS` | `PWSID`, `PWS_NAME`, `PWS_TYPE_CODE`, `POPULATION_SERVED_COUNT`, `PRIMARY_SOURCE_CODE` | System metadata |
| `SDWA_GEOGRAPHIC_AREAS` | `PWSID`, `ZIP_CODE_SERVED`, `CITY_SERVED`, `COUNTY_SERVED` | **ZIP → PWS** join |
| `SDWA_VIOLATIONS_ENFORCEMENT` | `PWSID`, `VIOLATION_CODE`, `CONTAMINANT_CODE`, `IS_HEALTH_BASED_IND`, `COMPL_PER_BEGIN_DATE` | Violation history |
| `SDWA_LCR_SAMPLES` | `PWSID`, `CONTAMINANT_CODE`, `SAMPLE_MEASURE`, `UNIT_OF_MEASURE` | Lead (`PB90`) / copper (`CU90`) |

Programmatic alternative: the **Envirofacts** REST API
(`https://data.epa.gov/efservice/...`) exposes the same SDWIS tables as JSON/CSV.

Tables are keyed by `PWSID` and `SUBMISSIONYEARQUARTER`.

---

## 5. USGS water hardness (ground truth)

USGS publishes water-hardness data (mg/L as CaCO₃) via its data catalog
(`https://data.usgs.gov/datacatalog/`, topic "water hardness") and the
hardness/alkalinity program page. Where a curated national table is incomplete,
derive hardness from WQP `Hardness, Ca, Mg` (or compute from `Calcium` +
`Magnesium`). Classes: soft `<60`, moderate `61–120`, hard `121–180`,
very hard `>180`.

---

## 6. Census ZCTA + HUD crosswalk (geo join)

**ZCTA Gazetteer (centroids)** — tab-delimited, has `GEOID`, `INTPTLAT`,
`INTPTLONG`, `ALAND`, `AWATER`:

```
https://www2.census.gov/geo/docs/maps-data/data/gazetteer/<YEAR>_Gazetteer/<YEAR>_Gaz_zcta_national.zip
```

**ZCTA TIGER/Line polygons** (for point-in-polygon station assignment):

```
https://www2.census.gov/geo/tiger/TIGER<YEAR>/ZCTA520/
```

**HUD-USPS ZIP crosswalk** (ZIP ↔ county/tract with residential ratios):
<https://www.huduser.gov/portal/datasets/usps_crosswalk.html> (free API token
available). Use `RES_RATIO` to weight ZIPs that span multiple counties.

---

## 7. Products — NSF / WQA / Amazon

- **NSF certified DWTU listings:** <https://info.nsf.org/Certified/dwtu/> — search
  by NSF/ANSI standard (42, 53, 58, 44, 55, 401) to get manufacturer, model, and
  certified contaminant-reduction claims. Scrape to CSV; respect NSF's terms.
- **WQA Gold Seal:** <https://www.wqa.org/find-products> — second certifier;
  dedupe against NSF by `manufacturer + model`.
- **Amazon Product Advertising API 5.0:**
  <https://webservices.amazon.com/paapi5/documentation/> — requires an Associates
  account; returns `ASIN`, title, brand, `Offers.Listings.Price`, and
  `DetailPageURL`. Match certified models to ASINs by brand+model; cache results
  and respect rate limits. Fallback to keyword affiliate search links where no
  ASIN match exists.

---

## NSF/ANSI standard → what it addresses (for the recommendation engine)

| Standard | Addresses |
|----------|-----------|
| NSF/ANSI 42 | Aesthetic: chlorine, taste/odor, particulates (carbon, sediment) |
| NSF/ANSI 53 | Health: lead, cysts, VOCs, chromium, PFOA/PFOS |
| NSF/ANSI 58 | Reverse osmosis: TDS, lead, arsenic, fluoride, nitrate |
| NSF/ANSI 44 | Cation-exchange water softeners (hardness) |
| NSF/ANSI 55 | UV disinfection (microbiological) |
| NSF/ANSI 62 | Distillation |
| NSF/ANSI 401 | Emerging contaminants (pharmaceuticals, etc.) |
| NSF/ANSI 61 | Drinking-water system components (commercial/industrial) |

This table is the bridge encoded in
[`../data/product_recommendation_map.csv`](../data/product_recommendation_map.csv).
