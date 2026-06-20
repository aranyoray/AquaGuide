# AquaGuide

**Personalized water-quality intelligence and water-treatment product recommendations, by ZIP code.**

A user enters a ZIP code (or GPS). AquaGuide shows the local water health for the
last ~5 years and recommends the best-fit water-treatment products (purifier,
filters, softener, heater, industrial) for that location's specific water-quality
profile, with live prices and purchase links.

> **Status: Phase 1 - Data identification.** This repository currently contains
> the **dataset catalog** that the rest of the pipeline is built on. See
> [`data/`](data/) and the [roadmap](docs/ROADMAP.md).

---

## What's in this repo right now

The first deliverable is the answer to *"which datasets, and which columns from
each?"* That lives in [`data/`](data/) as four CSVs:

| File | What it is |
|------|------------|
| [`data/datasets_catalog.csv`](data/datasets_catalog.csv) | **Master catalog** of every source dataset (17), with provider, access method, URL, format, cost, coverage, resolution, license, and the **necessary columns** to pull from each. |
| [`data/data_dictionary.csv`](data/data_dictionary.csv) | Per-column detail (type, unit, example, what it's used for) for the key columns we ingest. |
| [`data/target_characteristics.csv`](data/target_characteristics.csv) | The water-quality indices we model (BOD, pH, turbidity, hardness, NDWI, lead, nitrate, arsenic, TDS, chlorine) with their WQP characteristic names, units, health thresholds, and primary treatment. |
| [`data/product_recommendation_map.csv`](data/product_recommendation_map.csv) | The rules linking a water condition (e.g. *hardness > 120 mg/L*) to a product category and NSF/ANSI standard. |

All four are generated (with correct CSV escaping) from a single source of truth:

```bash
python3 scripts/build_catalog.py
```

Edit the Python lists in [`scripts/build_catalog.py`](scripts/build_catalog.py)
and re-run to regenerate.

---

## The data layers

AquaGuide fuses six categories of public data and joins them on **location**:

```mermaid
flowchart TD
    subgraph Satellite["🛰️ Satellite / geospatial (NDWI)"]
        S2["Sentinel-2 L2A<br/>(Sentinel Hub / Copernicus / AWS)"]
        JRC["JRC Global Surface Water<br/>(water-body extent)"]
    end
    subgraph InSitu["🧪 In-situ water chemistry"]
        WQP["EPA/USGS Water Quality Portal<br/>BOD · pH · turbidity · hardness"]
        NWIS["USGS NWIS"]
    end
    subgraph Drinking["🚰 Drinking-water regulatory"]
        SDWA["EPA ECHO / SDWIS<br/>violations · lead/copper · PWS↔ZIP"]
    end
    subgraph Truth["🎯 Ground truth"]
        HARD["USGS water hardness"]
    end
    subgraph Geo["📍 Geo join"]
        ZCTA["Census ZCTA + HUD ZIP crosswalk"]
    end
    subgraph Prod["🛍️ Products"]
        NSF["NSF / WQA certified units"]
        AMZ["Amazon PA-API (price + link)"]
    end

    S2 --> FUSE[(ZIP-indexed<br/>water-health panel<br/>~42k ZIP × indices × 5y)]
    JRC --> FUSE
    WQP --> FUSE
    NWIS --> FUSE
    SDWA --> FUSE
    HARD --> MODEL
    ZCTA --> FUSE
    FUSE --> MODEL["Models:<br/>polynomial regression +<br/>quality/pollution classifier"]
    MODEL --> REC["Recommendation engine<br/>(condition → NSF standard → product)"]
    NSF --> REC
    AMZ --> REC
    REC --> APP["User app:<br/>ZIP/GPS → water health + products"]
```

### 1. Satellite / geospatial — NDWI
Sentinel-2 multispectral imagery gives a remote proxy for surface-water presence
and turbidity. The **Normalized Difference Water Index**:

```
NDWI  = (B03 − B08) / (B03 + B08)      # McFeeters 1996 (green, NIR)
MNDWI = (B03 − B11) / (B03 + B11)      # Xu 2006 (green, SWIR) – better in built-up areas
```

Sentinel Hub's Statistical API returns mean/stdev/percentiles per water-body AOI
directly — the *"4–5 numbers per water body"* in the spec — so we don't have to
process full rasters for the time series.

### 2. In-situ water chemistry
The **Water Quality Portal** (EPA + USGS + NWQMC, 400+ agencies) is the primary
source for measured **BOD, pH, turbidity, and hardness**. We query by
characteristic, state/county/bbox, and date range, then join station coordinates
to ZIP codes.

### 3. Drinking-water regulatory
**EPA ECHO / SDWIS** ties each public water system to the **ZIP codes it serves**
and exposes violations and lead/copper sample results — the direct link from a
user's ZIP to their tap-water risk profile.

### 4. Ground truth
**USGS water hardness** (mg/L as CaCO₃) provides labels to train and validate the
water-quality model (the spec's *"ground truth — water hardness/fit"*).

### 5. Geo join
**Census ZCTA** centroids/polygons + the **HUD-USPS ZIP crosswalk** turn a typed
ZIP into a point/polygon for spatial joins against stations and water bodies.

### 6. Products
**NSF-certified** (and **WQA Gold Seal**) treatment-unit listings tell us exactly
which contaminants each product is *certified* to reduce. The **Amazon Product
Advertising API** adds live price and a purchase link.

---

## How a ZIP query will flow (target product)

1. User enters ZIP / GPS → resolve to ZCTA centroid + polygon.
2. Pull that area's water-health panel: in-situ indices (WQP/NWIS), drinking-water
   violations (SDWA), and NDWI trend (Sentinel-2) for the last ~5 years.
3. Score the current water profile against `target_characteristics.csv` thresholds.
4. Apply `product_recommendation_map.csv` rules → product categories + NSF standards.
5. Rank certified products that match those standards; attach price + buy link.
6. Render: **water health (5-yr trends)** + **recommended products by heading**
   (purifier / filters / softener / heater / industrial).

The full build-out is described in [`docs/ROADMAP.md`](docs/ROADMAP.md); detailed
access instructions and API examples for every source are in
[`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

---

## Repository layout

```
AquaGuide/
├── README.md
├── data/
│   ├── datasets_catalog.csv            # master catalog (primary deliverable)
│   ├── data_dictionary.csv             # per-column detail
│   ├── target_characteristics.csv      # indices modeled + thresholds
│   └── product_recommendation_map.csv  # condition → product mapping
├── docs/
│   ├── DATA_SOURCES.md                 # access instructions + API examples
│   └── ROADMAP.md                      # full pipeline plan (Phases 1–6)
└── scripts/
    └── build_catalog.py                # regenerates the data/ CSVs
```

## Data licensing note
US federal sources (EPA, USGS, Census, HUD) are public domain. Copernicus/Sentinel
is free open data (attribution). **NSF/WQA listings and Amazon PA-API have their
own terms** — review them before scraping/redistribution and prefer official APIs.
