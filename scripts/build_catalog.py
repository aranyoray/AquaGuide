#!/usr/bin/env python3
"""Build the AquaGuide dataset catalog and companion reference CSVs.

This script is the single source of truth for the data layer of AquaGuide.
Editing the Python lists below and re-running it regenerates every CSV in
``data/`` with correct CSV quoting/escaping.

Outputs (written to ../data/):
  * datasets_catalog.csv          - master catalog of every source dataset
  * data_dictionary.csv           - per-column detail for the columns we pull
  * target_characteristics.csv    - water-quality indices we model + thresholds
  * product_recommendation_map.csv- water condition -> treatment product mapping

Run:  python3 scripts/build_catalog.py
"""
from __future__ import annotations

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.normpath(os.path.join(HERE, "..", "data"))


# ---------------------------------------------------------------------------
# 1. Master dataset catalog
# ---------------------------------------------------------------------------
# pipeline_role legend:
#   ingest_satellite | ingest_insitu | ingest_drinking_water |
#   ground_truth | geo_join | products
CATALOG_FIELDS = [
    "dataset_id",
    "dataset_name",
    "category",
    "provider",
    "pipeline_role",
    "target_variables",
    "necessary_columns",
    "access_method",
    "access_url",
    "format",
    "auth_required",
    "cost",
    "update_frequency",
    "spatial_coverage",
    "spatial_resolution",
    "temporal_coverage",
    "license",
    "description",
    "notes",
]

CATALOG = [
    {
        "dataset_id": "sentinel2_l2a_sentinelhub",
        "dataset_name": "Sentinel-2 L2A (Sentinel Hub Process API)",
        "category": "satellite",
        "provider": "Sentinel Hub / Copernicus (ESA)",
        "pipeline_role": "ingest_satellite",
        "target_variables": "NDWI; MNDWI; water_extent",
        "necessary_columns": (
            "B03_green_560nm_10m; B08_NIR_842nm_10m; B11_SWIR_1610nm_20m; "
            "B04_red_665nm_10m; SCL_scene_classification; dataMask; "
            "acquisition_date; geometry/bbox"
        ),
        "access_method": "REST API (Process API / Statistical API)",
        "access_url": "https://www.sentinel-hub.com/develop/api/",
        "format": "GeoTIFF; PNG; JSON (statistics)",
        "auth_required": "yes (OAuth client id/secret)",
        "cost": "freemium (processing units); free tier available",
        "update_frequency": "~5 day revisit per location",
        "spatial_coverage": "global",
        "spatial_resolution": "10m (B03/B04/B08); 20m (B11)",
        "temporal_coverage": "2015-present",
        "license": "Copernicus open data (free, attribution)",
        "description": (
            "Atmospherically corrected (L2A) Sentinel-2 multispectral imagery. "
            "NDWI = (B03-B08)/(B03+B08); MNDWI = (B03-B11)/(B03+B11). Used to "
            "derive per-waterbody water indices and surface-water extent."
        ),
        "notes": (
            "Use the Statistical API to return mean/stdev NDWI per AOI directly "
            "(the '4-5 numbers' per water body in the spec). Mask clouds via SCL."
        ),
    },
    {
        "dataset_id": "sentinel2_copernicus_dataspace",
        "dataset_name": "Sentinel-2 (Copernicus Data Space Ecosystem)",
        "category": "satellite",
        "provider": "Copernicus Data Space Ecosystem (ESA)",
        "pipeline_role": "ingest_satellite",
        "target_variables": "NDWI; MNDWI; water_extent",
        "necessary_columns": (
            "B03; B08; B11; B04; SCL; dataMask; acquisition_date; tile_id; "
            "cloud_cover_pct; geometry"
        ),
        "access_method": "OData/STAC catalog + Process API (Sentinel Hub compatible)",
        "access_url": "https://dataspace.copernicus.eu/",
        "format": "SAFE; GeoTIFF; JSON",
        "auth_required": "yes (free account / OAuth)",
        "cost": "free",
        "update_frequency": "~5 day revisit",
        "spatial_coverage": "global",
        "spatial_resolution": "10-20m",
        "temporal_coverage": "2015-present",
        "license": "Copernicus open data (free, attribution)",
        "description": (
            "Free official Copernicus access to Sentinel-2. Same band math as "
            "Sentinel Hub; preferred zero-cost alternative for bulk backfill."
        ),
        "notes": "Best for the 5-year historical backfill at no cost.",
    },
    {
        "dataset_id": "sentinel2_aws_earthsearch",
        "dataset_name": "Sentinel-2 COGs on AWS Open Data (Earth Search STAC)",
        "category": "satellite",
        "provider": "Element 84 / AWS Open Data",
        "pipeline_role": "ingest_satellite",
        "target_variables": "NDWI; MNDWI",
        "necessary_columns": (
            "assets.green(B03); assets.nir(B08); assets.swir16(B11); assets.scl; "
            "properties.datetime; properties.eo:cloud_cover; bbox; geometry"
        ),
        "access_method": "STAC API + cloud-optimized GeoTIFF (S3)",
        "access_url": "https://earth-search.aws.element84.com/v1",
        "format": "COG (GeoTIFF); STAC JSON",
        "auth_required": "no (anonymous S3)",
        "cost": "free (requester pays egress in some regions)",
        "update_frequency": "~5 day revisit",
        "spatial_coverage": "global",
        "spatial_resolution": "10-20m",
        "temporal_coverage": "2015-present",
        "license": "open (CC-BY)",
        "description": (
            "Serverless access to Sentinel-2 L2A COGs; read only the bands/window "
            "needed per AOI with rasterio/stackstac without downloading scenes."
        ),
        "notes": "Most scalable for 42k AOIs x 5 years; pairs well with stackstac.",
    },
    {
        "dataset_id": "jrc_global_surface_water",
        "dataset_name": "JRC Global Surface Water (Pekel et al.)",
        "category": "satellite",
        "provider": "EC Joint Research Centre",
        "pipeline_role": "ground_truth",
        "target_variables": "water_occurrence; seasonality; water_extent",
        "necessary_columns": (
            "occurrence; change_intensity; seasonality; recurrence; "
            "transitions; max_extent; geometry"
        ),
        "access_method": "Tile download / Google Earth Engine asset",
        "access_url": "https://global-surface-water.appspot.com/",
        "format": "GeoTIFF",
        "auth_required": "no (download); GEE account for API",
        "cost": "free",
        "update_frequency": "annual",
        "spatial_coverage": "global",
        "spatial_resolution": "30m",
        "temporal_coverage": "1984-present",
        "license": "open (free, attribution)",
        "description": (
            "Validated surface-water occurrence layer. Ground-truth/QA the NDWI "
            "water masks and locate the local water bodies per ZIP."
        ),
        "notes": "Use to define stable AOIs (water-body polygons) for NDWI sampling.",
    },
    {
        "dataset_id": "epa_wqp_results",
        "dataset_name": "Water Quality Portal - Result service",
        "category": "water_quality",
        "provider": "EPA / USGS / NWQMC",
        "pipeline_role": "ingest_insitu",
        "target_variables": "BOD; pH; turbidity; hardness; lead; nitrate; arsenic; TDS",
        "necessary_columns": (
            "MonitoringLocationIdentifier; ActivityStartDate; CharacteristicName; "
            "ResultMeasureValue; ResultMeasure/MeasureUnitCode; "
            "ResultSampleFractionText; ActivityMediaName; "
            "ResultDetectionConditionText; ResultStatusIdentifier"
        ),
        "access_method": "REST web service (Result endpoint)",
        "access_url": "https://www.waterqualitydata.us/data/Result/search",
        "format": "CSV; TSV; Excel; KML; WQX-XML",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "continuous (varies by reporting agency)",
        "spatial_coverage": "United States (400+ agencies)",
        "spatial_resolution": "point (monitoring station)",
        "temporal_coverage": "historical-present (decades for many sites)",
        "license": "public domain (US Gov)",
        "description": (
            "Primary in-situ water-chemistry source. Query by characteristicName, "
            "statecode/countycode, bBox, and startDateLo/startDateHi. Filter to "
            "the indices in target_characteristics.csv."
        ),
        "notes": (
            "Big pulls: chunk by state/county/year. CharacteristicName for BOD = "
            "'Biochemical oxygen demand, standard conditions'."
        ),
    },
    {
        "dataset_id": "epa_wqp_stations",
        "dataset_name": "Water Quality Portal - Station service",
        "category": "water_quality",
        "provider": "EPA / USGS / NWQMC",
        "pipeline_role": "geo_join",
        "target_variables": "station_location",
        "necessary_columns": (
            "MonitoringLocationIdentifier; MonitoringLocationName; "
            "MonitoringLocationTypeName; LatitudeMeasure; LongitudeMeasure; "
            "StateCode; CountyCode; HUCEightDigitCode"
        ),
        "access_method": "REST web service (Station endpoint)",
        "access_url": "https://www.waterqualitydata.us/data/Station/search",
        "format": "CSV; TSV; Excel; KML",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "continuous",
        "spatial_coverage": "United States",
        "spatial_resolution": "point",
        "temporal_coverage": "n/a (metadata)",
        "license": "public domain (US Gov)",
        "description": (
            "Station metadata + coordinates. Join to Result rows on "
            "MonitoringLocationIdentifier, then spatial-join to ZCTA for ZIP roll-up."
        ),
        "notes": "Lat/Lon let us assign each measurement to a ZIP code.",
    },
    {
        "dataset_id": "usgs_nwis_qw",
        "dataset_name": "USGS NWIS Water-Quality / Daily Values",
        "category": "water_quality",
        "provider": "USGS",
        "pipeline_role": "ingest_insitu",
        "target_variables": "pH; turbidity; hardness; specific_conductance",
        "necessary_columns": (
            "site_no; station_nm; dec_lat_va; dec_long_va; sample_dt; "
            "parm_cd; result_va; remark_cd; parameter_units"
        ),
        "access_method": "REST (waterservices.usgs.gov) / dataRetrieval",
        "access_url": "https://waterservices.usgs.gov/",
        "format": "RDB; WaterML; JSON; CSV",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "real-time to daily",
        "spatial_coverage": "United States",
        "spatial_resolution": "point (gage)",
        "temporal_coverage": "historical-present",
        "license": "public domain (US Gov)",
        "description": (
            "USGS gage network; overlaps WQP but adds continuous/real-time series "
            "(e.g. turbidity, specific conductance). Parameter codes: pH=00400, "
            "turbidity=63680, hardness=00900."
        ),
        "notes": "Use for high-frequency series to densify the monthly panel.",
    },
    {
        "dataset_id": "epa_echo_sdwa",
        "dataset_name": "EPA ECHO - SDWA bulk downloads",
        "category": "drinking_water",
        "provider": "EPA ECHO (SDWIS)",
        "pipeline_role": "ingest_drinking_water",
        "target_variables": "violations; contaminants; lead; copper; population_served",
        "necessary_columns": (
            "PWSID; PWS_NAME; PWS_TYPE_CODE; POPULATION_SERVED_COUNT; "
            "PRIMARY_SOURCE_CODE; VIOLATION_CODE; CONTAMINANT_CODE; "
            "IS_HEALTH_BASED_IND; COMPL_PER_BEGIN_DATE; VIOL_MEASURE; UNIT_OF_MEASURE"
        ),
        "access_method": "Bulk ZIP of CSV tables",
        "access_url": "https://echo.epa.gov/tools/data-downloads",
        "format": "CSV (zipped, multiple tables)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "quarterly (SUBMISSIONYEARQUARTER)",
        "spatial_coverage": "United States (~160k public water systems)",
        "spatial_resolution": "public water system (served area)",
        "temporal_coverage": "rolling history",
        "license": "public domain (US Gov)",
        "description": (
            "Regulatory drinking-water compliance: systems, violations, contaminant "
            "codes, and lead/copper sample results. Tables keyed by PWSID and "
            "SUBMISSIONYEARQUARTER."
        ),
        "notes": "Pairs with SDWA_GEOGRAPHIC_AREAS for ZIP-level service mapping.",
    },
    {
        "dataset_id": "epa_sdwa_geographic_areas",
        "dataset_name": "EPA SDWA - Geographic Areas (ZIP served)",
        "category": "drinking_water",
        "provider": "EPA ECHO (SDWIS)",
        "pipeline_role": "geo_join",
        "target_variables": "zip_to_pws",
        "necessary_columns": (
            "PWSID; CITY_SERVED; COUNTY_SERVED; ZIP_CODE_SERVED; STATE_SERVED; "
            "AREA_TYPE_CODE"
        ),
        "access_method": "Bulk ZIP of CSV tables (table within SDWA download)",
        "access_url": "https://echo.epa.gov/tools/data-downloads",
        "format": "CSV",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "quarterly",
        "spatial_coverage": "United States",
        "spatial_resolution": "ZIP / city / county served",
        "temporal_coverage": "current",
        "license": "public domain (US Gov)",
        "description": (
            "Maps each public water system (PWSID) to the ZIP codes / cities / "
            "counties it serves - the direct bridge from a user's ZIP to its "
            "drinking-water system and that system's contaminant profile."
        ),
        "notes": "Critical join table for the ZIP-code-driven user query.",
    },
    {
        "dataset_id": "epa_sdwa_lcr_samples",
        "dataset_name": "EPA SDWA - Lead & Copper Rule samples",
        "category": "drinking_water",
        "provider": "EPA ECHO (SDWIS)",
        "pipeline_role": "ingest_drinking_water",
        "target_variables": "lead; copper",
        "necessary_columns": (
            "PWSID; CONTAMINANT_CODE; SAMPLE_MEASURE; UNIT_OF_MEASURE; "
            "SAMPLING_END_DATE; RESULT_SIGN_CODE"
        ),
        "access_method": "Bulk ZIP of CSV tables (table within SDWA download)",
        "access_url": "https://echo.epa.gov/tools/data-downloads",
        "format": "CSV",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "quarterly",
        "spatial_coverage": "United States",
        "spatial_resolution": "public water system",
        "temporal_coverage": "rolling history",
        "license": "public domain (US Gov)",
        "description": (
            "90th-percentile lead/copper sample results per system - strong signal "
            "for recommending lead-reduction (NSF/ANSI 53) and RO (NSF/ANSI 58)."
        ),
        "notes": "Lead contaminant code 'PB90'; copper 'CU90'.",
    },
    {
        "dataset_id": "usgs_water_hardness",
        "dataset_name": "USGS Water Hardness (surface/ground water)",
        "category": "ground_truth",
        "provider": "USGS",
        "pipeline_role": "ground_truth",
        "target_variables": "hardness_as_CaCO3; hardness_class",
        "necessary_columns": (
            "site_no; dec_lat_va; dec_long_va; hardness_mg_l_CaCO3; "
            "hardness_class; sample_dt"
        ),
        "access_method": "Data catalog download / derived from WQP & NWIS",
        "access_url": "https://water.usgs.gov/owq/hardness-alkalinity.html",
        "format": "CSV; GeoTIFF (map)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "periodic",
        "spatial_coverage": "United States",
        "spatial_resolution": "point + interpolated map",
        "temporal_coverage": "multi-decadal",
        "license": "public domain (US Gov)",
        "description": (
            "Ground-truth hardness labels (mg/L as CaCO3) for training/validating "
            "the water-quality model. Classes: soft <60, moderate 61-120, hard "
            "121-180, very hard >180."
        ),
        "notes": (
            "Hardness is the spec's 'ground truth - water hardness/fit'. Derive "
            "from WQP 'Hardness, Ca, Mg' where the curated set is incomplete."
        ),
    },
    {
        "dataset_id": "census_zcta_gazetteer",
        "dataset_name": "Census ZCTA Gazetteer (centroids)",
        "category": "geospatial",
        "provider": "US Census Bureau",
        "pipeline_role": "geo_join",
        "target_variables": "zip_centroid",
        "necessary_columns": (
            "GEOID(ZCTA5); INTPTLAT; INTPTLONG; ALAND; AWATER; "
            "ALAND_SQMI; AWATER_SQMI"
        ),
        "access_method": "Bulk file download",
        "access_url": "https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html",
        "format": "TXT (tab-delimited)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "annual",
        "spatial_coverage": "United States (~33k ZCTAs)",
        "spatial_resolution": "ZCTA centroid",
        "temporal_coverage": "current vintage",
        "license": "public domain (US Gov)",
        "description": (
            "Internal-point lat/lon for every ZCTA - the anchor for 'user enters "
            "ZIP -> here is your location' and for nearest-waterbody lookup."
        ),
        "notes": "AWATER flags ZCTAs that contain water bodies worth sampling.",
    },
    {
        "dataset_id": "census_zcta_tiger",
        "dataset_name": "Census ZCTA TIGER/Line boundaries",
        "category": "geospatial",
        "provider": "US Census Bureau",
        "pipeline_role": "geo_join",
        "target_variables": "zip_polygon",
        "necessary_columns": "ZCTA5CE20(GEOID20); geometry(polygon); ALAND20; AWATER20",
        "access_method": "Shapefile download",
        "access_url": "https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html",
        "format": "Shapefile (.shp/.dbf)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "annual",
        "spatial_coverage": "United States",
        "spatial_resolution": "ZCTA polygon",
        "temporal_coverage": "current vintage",
        "license": "public domain (US Gov)",
        "description": (
            "ZCTA polygons used to spatially assign each WQP/NWIS station and each "
            "water body to a ZIP code (point-in-polygon)."
        ),
        "notes": "Reproject to match station coordinates (typically EPSG:4269/4326).",
    },
    {
        "dataset_id": "hud_usps_zip_crosswalk",
        "dataset_name": "HUD-USPS ZIP Code Crosswalk",
        "category": "geospatial",
        "provider": "HUD",
        "pipeline_role": "geo_join",
        "target_variables": "zip_to_county_tract",
        "necessary_columns": "ZIP; COUNTY; TRACT; RES_RATIO; BUS_RATIO; OTH_RATIO; TOT_RATIO",
        "access_method": "File download / HUD API",
        "access_url": "https://www.huduser.gov/portal/datasets/usps_crosswalk.html",
        "format": "XLSX; CSV",
        "auth_required": "no (API token optional)",
        "cost": "free",
        "update_frequency": "quarterly",
        "spatial_coverage": "United States",
        "spatial_resolution": "ZIP <-> county/tract",
        "temporal_coverage": "current + historical quarters",
        "license": "public (US Gov)",
        "description": (
            "Maps USPS ZIP codes (which are routes, not areas) to county/tract with "
            "allocation ratios. Reconciles USPS ZIPs to Census ZCTAs for joins."
        ),
        "notes": "Use RES_RATIO to weight when a ZIP spans multiple counties.",
    },
    {
        "dataset_id": "nsf_dwtu_listings",
        "dataset_name": "NSF Certified Drinking Water Treatment Units",
        "category": "products",
        "provider": "NSF International",
        "pipeline_role": "products",
        "target_variables": "product; certified_claims",
        "necessary_columns": (
            "manufacturer; trade_brand_name; model; nsf_ansi_standard; "
            "reduction_claims; certification_date; system_type"
        ),
        "access_method": "Web listing search (scrape) / certification lookup",
        "access_url": "https://info.nsf.org/Certified/dwtu/",
        "format": "HTML (scrape to CSV)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "continuous",
        "spatial_coverage": "global (US-focused)",
        "spatial_resolution": "n/a (product)",
        "temporal_coverage": "current",
        "license": "NSF terms (verify scraping/use terms)",
        "description": (
            "Authoritative list of certified treatment products and exactly which "
            "contaminants each reduces, by NSF/ANSI standard (42/53/58/44/55/401). "
            "The backbone of the recommendation engine's 'what actually works'."
        ),
        "notes": "Map reduction_claims to target_characteristics to rank products.",
    },
    {
        "dataset_id": "wqa_gold_seal",
        "dataset_name": "WQA Gold Seal Certified Products",
        "category": "products",
        "provider": "Water Quality Association",
        "pipeline_role": "products",
        "target_variables": "product; certified_claims",
        "necessary_columns": (
            "manufacturer; product_name; model; standard; contaminant_reduction; "
            "product_type"
        ),
        "access_method": "Web product search (scrape)",
        "access_url": "https://www.wqa.org/find-products",
        "format": "HTML (scrape to CSV)",
        "auth_required": "no",
        "cost": "free",
        "update_frequency": "continuous",
        "spatial_coverage": "US-focused",
        "spatial_resolution": "n/a (product)",
        "temporal_coverage": "current",
        "license": "WQA terms (verify use terms)",
        "description": (
            "Second independent certifier; broadens product coverage and "
            "cross-validates contaminant-reduction claims from NSF."
        ),
        "notes": "Deduplicate against NSF by manufacturer+model.",
    },
    {
        "dataset_id": "amazon_paapi",
        "dataset_name": "Amazon Product Advertising API",
        "category": "products",
        "provider": "Amazon",
        "pipeline_role": "products",
        "target_variables": "price; availability; affiliate_link",
        "necessary_columns": (
            "ASIN; ItemInfo.Title; ItemInfo.ByLineInfo.Brand; Offers.Listings.Price; "
            "DetailPageURL; CustomerReviews.StarRating; BrowseNodeInfo.Category"
        ),
        "access_method": "REST API (PA-API 5.0, signed)",
        "access_url": "https://webservices.amazon.com/paapi5/documentation/",
        "format": "JSON",
        "auth_required": "yes (Associate tag + access/secret key)",
        "cost": "free (requires Associates account + qualifying sales)",
        "update_frequency": "real-time",
        "spatial_coverage": "US marketplace",
        "spatial_resolution": "n/a (product)",
        "temporal_coverage": "current",
        "license": "Amazon Associates Program terms",
        "description": (
            "Live price/availability and monetizable purchase links for the "
            "recommended certified products surfaced to the user."
        ),
        "notes": (
            "Match certified models to ASINs by brand+model. Respect PA-API rate "
            "limits; cache results. Affiliate fallback: keyword search links."
        ),
    },
]


# ---------------------------------------------------------------------------
# 2. Data dictionary (per necessary column, for the columns we actually use)
# ---------------------------------------------------------------------------
DICT_FIELDS = [
    "dataset_id",
    "source_column",
    "standard_name",
    "data_type",
    "unit",
    "description",
    "example_value",
    "used_for",
]

DATA_DICTIONARY = [
    # Sentinel-2
    ("sentinel2_l2a_sentinelhub", "B03", "green_reflectance", "float", "reflectance 0-1",
     "Green band (~560nm), 10m", "0.082", "NDWI/MNDWI numerator"),
    ("sentinel2_l2a_sentinelhub", "B08", "nir_reflectance", "float", "reflectance 0-1",
     "Near-infrared band (~842nm), 10m", "0.041", "NDWI"),
    ("sentinel2_l2a_sentinelhub", "B11", "swir_reflectance", "float", "reflectance 0-1",
     "Short-wave infrared (~1610nm), 20m", "0.030", "MNDWI (better built-up suppression)"),
    ("sentinel2_l2a_sentinelhub", "SCL", "scene_classification", "int", "class code",
     "Scene classification layer (cloud/water/veg)", "6", "Cloud/shadow masking"),
    ("sentinel2_l2a_sentinelhub", "dataMask", "valid_pixel_mask", "int", "0/1",
     "Valid-data mask", "1", "Drop no-data pixels"),
    ("sentinel2_l2a_sentinelhub", "acquisition_date", "obs_date", "date", "YYYY-MM-DD",
     "Image acquisition date", "2024-07-12", "Time index for the panel"),
    # WQP Results
    ("epa_wqp_results", "MonitoringLocationIdentifier", "station_id", "string", "n/a",
     "Unique monitoring station ID", "USGS-01646500", "Join key to station/ZIP"),
    ("epa_wqp_results", "ActivityStartDate", "sample_date", "date", "YYYY-MM-DD",
     "Date the sample was collected", "2023-08-15", "Monthly time index"),
    ("epa_wqp_results", "CharacteristicName", "parameter", "string", "n/a",
     "Measured characteristic name", "pH", "Filter to BOD/pH/turbidity/hardness"),
    ("epa_wqp_results", "ResultMeasureValue", "value", "float", "varies",
     "Measured numeric result", "7.4", "The measurement itself"),
    ("epa_wqp_results", "ResultMeasure/MeasureUnitCode", "unit", "string", "n/a",
     "Unit of the result", "mg/l", "Unit normalization"),
    ("epa_wqp_results", "ResultSampleFractionText", "fraction", "string", "n/a",
     "Sample fraction (total/dissolved)", "Total", "Disambiguate hardness/metals"),
    ("epa_wqp_results", "ResultDetectionConditionText", "detection_flag", "string", "n/a",
     "Non-detect / detection condition", "Not Detected", "Handle censored values"),
    # WQP Stations
    ("epa_wqp_stations", "LatitudeMeasure", "latitude", "float", "deg",
     "Station latitude", "38.9476", "Point-in-polygon to ZCTA"),
    ("epa_wqp_stations", "LongitudeMeasure", "longitude", "float", "deg",
     "Station longitude", "-77.1196", "Point-in-polygon to ZCTA"),
    ("epa_wqp_stations", "MonitoringLocationTypeName", "station_type", "string", "n/a",
     "Type of monitoring location", "Stream", "Filter to relevant water bodies"),
    # ECHO SDWA
    ("epa_echo_sdwa", "PWSID", "pws_id", "string", "n/a",
     "Public water system ID", "CA1910067", "Join across SDWA tables"),
    ("epa_echo_sdwa", "CONTAMINANT_CODE", "contaminant_code", "string", "n/a",
     "SDWIS contaminant code", "1040", "Map to target characteristic"),
    ("epa_echo_sdwa", "POPULATION_SERVED_COUNT", "population_served", "int", "people",
     "Population served by the system", "120000", "Weight/rank ZIP risk"),
    ("epa_sdwa_geographic_areas", "ZIP_CODE_SERVED", "zip", "string", "n/a",
     "ZIP code served by the PWS", "90012", "User-ZIP -> PWS lookup"),
    ("epa_sdwa_lcr_samples", "SAMPLE_MEASURE", "lead_copper_value", "float", "mg/L",
     "Lead/copper 90th-percentile sample value", "0.012", "Trigger lead-reduction products"),
    # USGS hardness
    ("usgs_water_hardness", "hardness_mg_l_CaCO3", "hardness", "float", "mg/L as CaCO3",
     "Water hardness", "145", "Ground-truth label for model"),
    ("usgs_water_hardness", "hardness_class", "hardness_class", "string", "n/a",
     "soft/moderate/hard/very_hard", "hard", "Classification target + softener trigger"),
    # Census / HUD
    ("census_zcta_gazetteer", "GEOID", "zcta", "string", "n/a",
     "5-digit ZCTA code", "90012", "Primary ZIP key"),
    ("census_zcta_gazetteer", "INTPTLAT", "zip_lat", "float", "deg",
     "ZCTA internal-point latitude", "34.0608", "User location anchor"),
    ("census_zcta_gazetteer", "INTPTLONG", "zip_lon", "float", "deg",
     "ZCTA internal-point longitude", "-118.2380", "User location anchor"),
    ("hud_usps_zip_crosswalk", "RES_RATIO", "res_ratio", "float", "ratio 0-1",
     "Residential address share for ZIP-county pair", "0.83", "Weight multi-county ZIPs"),
    # Products
    ("nsf_dwtu_listings", "nsf_ansi_standard", "standard", "string", "n/a",
     "NSF/ANSI standard certified against", "NSF/ANSI 53", "Match to contaminant need"),
    ("nsf_dwtu_listings", "reduction_claims", "claims", "string", "n/a",
     "Contaminants the unit is certified to reduce", "Lead; Cyst; VOC", "Rank products vs water profile"),
    ("amazon_paapi", "ASIN", "asin", "string", "n/a",
     "Amazon product identifier", "B07XYZ1234", "Product link/price key"),
    ("amazon_paapi", "Offers.Listings.Price", "price", "float", "USD",
     "Current listing price", "189.99", "Show price to user"),
    ("amazon_paapi", "DetailPageURL", "product_url", "string", "n/a",
     "Affiliate product URL", "https://www.amazon.com/dp/B07XYZ1234", "Embed buy link"),
]


# ---------------------------------------------------------------------------
# 3. Target characteristics (the indices we model) + thresholds
# ---------------------------------------------------------------------------
TARGET_FIELDS = [
    "index_key",
    "display_name",
    "wqp_characteristic_names",
    "typical_unit",
    "guideline_source",
    "healthy_range",
    "concern_threshold",
    "source_datasets",
    "primary_treatment",
]

TARGETS = [
    ("ph", "pH", "pH", "std units", "EPA Secondary (SMCL)",
     "6.5-8.5", "<6.5 or >8.5", "epa_wqp_results; usgs_nwis_qw",
     "pH neutralizer / soda-ash feed"),
    ("turbidity", "Turbidity", "Turbidity", "NTU", "EPA Treatment Technique",
     "<=1 NTU", ">5 NTU", "epa_wqp_results; usgs_nwis_qw; sentinel2_l2a_sentinelhub",
     "Sediment filtration + UV"),
    ("bod", "Biochemical Oxygen Demand",
     "Biochemical oxygen demand, standard conditions; BOD", "mg/L",
     "Organic-pollution indicator", "<2 mg/L", ">8 mg/L",
     "epa_wqp_results", "Carbon filtration / aeration (source indicator)"),
    ("hardness", "Hardness (Ca, Mg)",
     "Hardness, Ca, Mg; Total hardness; Calcium; Magnesium", "mg/L as CaCO3",
     "USGS classification", "<120 (soft-moderate)", ">180 (very hard)",
     "epa_wqp_results; usgs_water_hardness", "Water softener (NSF/ANSI 44)"),
    ("ndwi", "Normalized Difference Water Index",
     "derived from B03,B08", "index -1..1", "McFeeters (1996)",
     ">0.3 = open water", "turbidity/algae proxy shifts",
     "sentinel2_l2a_sentinelhub; sentinel2_aws_earthsearch",
     "Remote proxy (no direct treatment)"),
    ("lead", "Lead", "Lead", "ug/L", "EPA Action Level",
     "0 ug/L", ">15 ug/L", "epa_wqp_results; epa_sdwa_lcr_samples",
     "RO (NSF/ANSI 58) or NSF/ANSI 53 filter"),
    ("nitrate", "Nitrate", "Nitrate; Nitrate-N", "mg/L as N", "EPA MCL",
     "<10 mg/L", ">10 mg/L", "epa_wqp_results; epa_echo_sdwa",
     "RO or anion exchange"),
    ("arsenic", "Arsenic", "Arsenic", "ug/L", "EPA MCL",
     "<10 ug/L", ">10 ug/L", "epa_wqp_results; epa_echo_sdwa",
     "RO or activated alumina"),
    ("tds", "Total Dissolved Solids", "Total dissolved solids", "mg/L",
     "EPA Secondary (SMCL)", "<500 mg/L", ">500 mg/L", "epa_wqp_results",
     "Reverse osmosis (NSF/ANSI 58)"),
    ("chlorine", "Chlorine (taste/odor)", "Chlorine; Total residual chlorine",
     "mg/L", "EPA aesthetic", "0.2-2 mg/L (treated)", "taste/odor complaints",
     "epa_wqp_results", "Activated carbon (NSF/ANSI 42)"),
]


# ---------------------------------------------------------------------------
# 4. Product recommendation map (condition -> product category)
# ---------------------------------------------------------------------------
REC_FIELDS = [
    "condition",
    "trigger_rule",
    "recommended_category",
    "nsf_ansi_standard",
    "key_components",
    "install_scope",
    "example_use",
]

RECOMMENDATIONS = [
    ("High hardness", "hardness > 120 mg/L as CaCO3", "Water softener / conditioner",
     "NSF/ANSI 44", "ion-exchange resin tank; brine tank", "whole-house",
     "Protect water heater & appliances from scale"),
    ("Very hard + heating need", "hardness > 180 AND heating demand",
     "Water heater + scale control", "NSF/ANSI 44; heater listing",
     "tankless/heat-pump heater; scale inhibitor", "whole-house",
     "Spec's 'heater' category"),
    ("Lead present", "lead > 15 ug/L OR LCR PB90 high", "RO or lead-reduction filter",
     "NSF/ANSI 58; NSF/ANSI 53", "RO membrane; carbon block", "point-of-use (kitchen)",
     "Reduce lead at drinking tap"),
    ("High TDS / brackish", "TDS > 500 mg/L", "Reverse osmosis system",
     "NSF/ANSI 58", "RO membrane; pre/post carbon", "point-of-use",
     "Lower dissolved solids / taste"),
    ("High turbidity / sediment", "turbidity > 5 NTU", "Sediment pre-filtration",
     "NSF/ANSI 42 (mechanical)", "spin-down; pleated sediment filter", "whole-house",
     "Protect downstream units"),
    ("Microbial risk", "BOD high OR surface source OR coliform present",
     "UV disinfection + fine filtration", "NSF/ANSI 55; NSF/ANSI 244; NSF P231",
     "UV reactor; 1-micron prefilter", "whole-house / well",
     "Inactivate pathogens"),
    ("Chlorine taste/odor", "chlorine detected OR taste complaints",
     "Activated carbon filter", "NSF/ANSI 42", "GAC or carbon block", "POU / whole-house",
     "Improve taste & odor"),
    ("Low / corrosive pH", "pH < 6.5", "pH neutralizer",
     "acid-neutralizing media", "calcite/magnesia tank; soda-ash feed", "whole-house",
     "Reduce pipe corrosion & leaching"),
    ("Arsenic / nitrate", "arsenic > 10 ug/L OR nitrate > 10 mg/L",
     "RO or specialty media", "NSF/ANSI 58; NSF/ANSI 53",
     "RO; activated alumina; anion exchange", "point-of-use",
     "Remove regulated inorganics"),
    ("Emerging contaminants", "PFAS or pharmaceuticals detected",
     "RO + advanced carbon", "NSF/ANSI 58; NSF/ANSI 53; NSF/ANSI 401; NSF P473",
     "RO; catalytic carbon", "point-of-use", "Reduce PFAS/emerging compounds"),
    ("Industrial / high-volume", "industrial or commercial demand",
     "Commercial RO / multimedia", "NSF/ANSI 58; NSF/ANSI 61",
     "multimedia filter; commercial RO skid", "industrial",
     "Spec's 'industrial' category"),
]


def _write(path: str, fields, rows, as_dict: bool):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        if as_dict:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        else:
            writer = csv.writer(fh)
            writer.writerow(fields)
            writer.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    _write(os.path.join(DATA_DIR, "datasets_catalog.csv"),
           CATALOG_FIELDS, CATALOG, as_dict=True)
    _write(os.path.join(DATA_DIR, "data_dictionary.csv"),
           DICT_FIELDS, DATA_DICTIONARY, as_dict=False)
    _write(os.path.join(DATA_DIR, "target_characteristics.csv"),
           TARGET_FIELDS, TARGETS, as_dict=False)
    _write(os.path.join(DATA_DIR, "product_recommendation_map.csv"),
           REC_FIELDS, RECOMMENDATIONS, as_dict=False)


if __name__ == "__main__":
    main()
