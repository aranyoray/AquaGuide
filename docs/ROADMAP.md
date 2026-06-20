# AquaGuide — Build Roadmap

Six phases from raw public data to a ZIP-code water-quality + product app.
**Phase 1 is complete** (this repo's `data/` catalog); the rest is planned.

---

## Phase 1 — Data identification ✅ (this repo)
Identify the datasets and the exact columns needed from each.
**Deliverables:** [`data/datasets_catalog.csv`](../data/datasets_catalog.csv),
[`data/data_dictionary.csv`](../data/data_dictionary.csv),
[`data/target_characteristics.csv`](../data/target_characteristics.csv),
[`data/product_recommendation_map.csv`](../data/product_recommendation_map.csv).

## Phase 2 — Ingestion & preprocessing
Pull each source, then **clean and normalize** into one ZIP-indexed panel.
- **Ingest:** WQP/NWIS (in-situ), SDWA (drinking water), Sentinel-2 statistics
  (NDWI), Census/HUD (geo). One loader per `dataset_id`, cached to Parquet.
- **Clean:** drop/flag non-detects (`ResultDetectionConditionText`), handle
  censored values (e.g. ½ detection limit), remove QC-failed rows, dedupe.
- **Harmonize units** to the canonical unit in `target_characteristics.csv`
  (e.g. hardness → mg/L as CaCO₃; turbidity → NTU).
- **Spatial join:** point-in-polygon each station/water body into a **ZCTA**
  (Census polygons), reconciled to USPS ZIPs via the HUD crosswalk.
- **Aggregate** to **ZIP × month × index** (median + count + IQR).
- **Normalize** features (z-score or min–max) for modeling.

**Target panel size:** ~42k ZIPs × ~4–10 indices × ~60 months ≈ **1M+ rows**
(the spec's `42k × 4 × 5 = 1M`).

## Phase 3 — Relationship modeling (polynomial regression)
Fit interpretable relationships among indices, e.g. the spec's
`water_quality(NDWI) = a·BOD·x³ + b·pH·x² + …`.
- Polynomial regression to relate the remote signal (NDWI/MNDWI) to in-situ
  chemistry (BOD, pH, turbidity), enabling estimates where in-situ data is sparse.
- Report R², cross-validated error, and per-coefficient significance; keep the
  fitted polynomials as a transparent, explainable layer.

## Phase 4 — Quality / pollution model (trained on ground truth)
Use **USGS water hardness** (and other labeled targets) as ground truth to train a
model that classifies/scores water quality and pollution per ZIP.
- Tasks: hardness classification (soft/moderate/hard/very-hard) and a composite
  water-health score.
- Models: gradient-boosted trees (tabular) with the normalized panel features;
  validate spatially (hold out regions) to avoid leakage.
- Output a per-ZIP, per-period water-health profile feeding the recommender.

## Phase 5 — Product recommendation engine
Turn a water profile into ranked, certified products.
- **Scrape/ingest** NSF + WQA certified-product listings → which contaminants each
  product reduces (by NSF/ANSI standard).
- Apply the rules in
  [`product_recommendation_map.csv`](../data/product_recommendation_map.csv)
  (condition → category → standard) to the ZIP's profile.
- Rank matching certified products; enrich with **Amazon PA-API** price + buy link.
- Group output under headings: **purifier / filters / softener / heater /
  industrial**.

## Phase 6 — User-facing app
- Input: **ZIP code or GPS** → resolve to ZCTA.
- Show **water health for the last ~5 years** (trends per index) + a summary score.
- Show **recommended products by heading**, with price and purchase links.
- Stack suggestion: FastAPI/serverless backend over the precomputed panel +
  recommendations; lightweight web frontend with map + trend charts.

---

## Suggested tooling
`pandas`/`polars` + `pyarrow` (panel), `geopandas`/`shapely` (spatial join),
`rasterio`/`stackstac` + `sentinelhub-py` (NDWI), `dataRetrieval` (WQP/NWIS),
`scikit-learn` (polynomial regression) + `xgboost`/`lightgbm` (classifier).

## Open decisions to confirm
- **Geographic scope** for v1 (one state/metro vs. national 42k ZIPs).
- **Sentinel access**: free Copernicus/AWS vs. paid Sentinel Hub (cost vs. speed).
- **Product data**: which certifiers to scrape and whether to enroll in Amazon
  Associates now (affects whether links are monetizable).
