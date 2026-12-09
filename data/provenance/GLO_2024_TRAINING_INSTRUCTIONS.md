# GLO 2024 upload and Earth Engine training

Use **GLO_2024_with_ICIMOD_matches.zip** with **GEE_2024_Extract_Train_Explain.js**. The earlier unlabeled 2024 inspection ZIP is not interchangeable with this training upload.

The code includes extraction, training and evaluation. It is not a pretrained model. Actual remote-sensing extraction and classifier fitting run inside your Earth Engine project when you follow the steps below.

## 1. Upload one ZIP

1. In the Code Editor, open **Assets → NEW → Table upload → Shape files**.
2. Upload **GLO_2024_with_ICIMOD_matches.zip** without unzipping it.
3. Use asset name **GLO_2024_with_ICIMOD_matches** in project **deft-manifest-427011-p7**.
4. Wait for ingestion to complete. Its full asset ID should be:

   `projects/deft-manifest-427011-p7/assets/GLO_2024_with_ICIMOD_matches`

5. If your actual location/name differs, paste the actual asset ID into `LAKE_ASSET` at the top of the script.

There are **3,152** 2024 lake polygons in the upload, **32** retained historical PDGL geometric matches, and **891** eligible weak-label examples before remote-sensing completeness checks. The 891 comprise 32 positives and 859 unlisted comparisons. The other lake records remain available for inspection and, where appropriate, exploratory scoring.

## 2. Extract the GEE inputs once

1. Copy all of **GEE_2024_Extract_Train_Explain.js** into a new Code Editor script.
2. Leave `var STAGE = 'EXTRACT';`.
3. Check `LAKE_ASSET` and the desired `INPUTS_ASSET` destination.
4. Click **Run**. Expected console counts: **3152 / 32 / 891**, and **120 ERA5 monthly images**.
5. Open **Tasks**, click **Run** beside **GLO_2024_extract_inputs_v1**, and confirm the input-table export.
6. Wait until this task says **COMPLETED**. This is a batch export; it does not finish just because the script reaches its final line.

## 3. Train and evaluate

1. Change only `var STAGE = 'EXTRACT';` to `var STAGE = 'TRAIN';`.
2. Click **Run** again. The script loads the saved table, checks completeness, checks fold class counts, and fits the models.
3. Review the counts of retained PDGLs after input extraction. Some lakes may have missing MODIS values; the script reports exclusions and does not fill missing measurements with zero.
4. Read the CART and Random Forest confusion matrices and the per-fold metrics. The class order is **[0 = unlisted comparison, 1 = retained historical PDGL match]**.
5. Review actual CART rule text, RF global importance, and rule-text reconstruction checks. The rule-text check can report unavailable if GEE does not return a supported tree string; that is not a measured pass.
6. In **Tasks**, run the CSV exports you need. Optional classifier exports save the final fitted CART and RF models as reusable assets.

If an export asset already exists, use a new version suffix such as `_v2` in the relevant destination variables before re-exporting. The script does not overwrite existing assets. If a fold has too few examples after quality filtering and ERA5 pixel purging, it stops before fitting and displays the counts for review.

## Model inputs

| Predictor | Source and period | Extraction and meaning |
|---|---|---|
| `log_area` | GLO Sentinel-2, 2024 | Natural log of source lake area in km² |
| `elevation_m` | NASADEM, static terrain primarily from 2000 | Mean elevation in the 200 m outside-lake ring, metres; not a 2024 lake-level measurement |
| `surround_slope_deg` | NASADEM | Mean slope in the same ring, degrees; not dam stability |
| `warm_temp_c` | ERA5-Land, 2015–2024 | Mean June–September monthly air temperatures, °C, at the lake representative point on the native climate grid |
| `annual_precip_mm` | ERA5-Land, 2015–2024 | Sum of monthly precipitation totals divided by 10 years, converted to mm/year, at the representative point |
| `modis_lst_c` | MOD11A2 v6.1, June–September 2024 | QA-filtered daytime surface temperature, °C, averaged in a 2 km neighborhood; distinct from air temperature |
| `modis_snow_freq` | MOD10A1 v6.1, May–November 2024 | Frequency of snow detection among valid observations, averaged over valid land pixels in the 2 km neighborhood, 0–1 |

MODIS observation counts are exported as diagnostics. The neighborhood is a local context window, not a delineated upstream catchment. Source area uncertainty, temporal outlier flags, and 2017–2024 area growth are retained in the upload for inspection but are not default predictors. No ID, label, basin, country, fold number, longitude or latitude enters the model as a predictor.

Raster products are sampled at their native projection and nominal pixel size. NASADEM is about 30 m, MODIS LST about 1 km, MODIS snow about 500 m, and ERA5-Land about 11 km. Extraction does not create 30 m climate information. Snow and LST quality masks are defined explicitly in the code.

## Labels and interpretation

The source of the positive designation remains **ICIMOD's assessment published in 2020, based on the 2015 inventory**. The newer GLO inventory does not supply independently assessed 2024 danger labels.

- **`match_y = 1`:** one of the 32 retained historical PDGL candidates, transferred through its exact Hi-MAG 2015 ID to a unique high-overlap 2024 GLO polygon. The minimum polygon intersection-over-union across these matches is approximately **0.486**. These are reproducible geometric candidates, not completed specialist validation.
- **`match_y = 0`:** a comparison lake absent from the retained positive list. Eligibility requires a glacier-fed lake with an older mapped counterpart, sufficient polygon overlap, and no conflict with excluded/positive areas. This does **not** constitute a reviewed ICIMOD negative designation or proof that the lake is safe.
- **`review_y = -1`:** every row remains unreviewed. The script never treats -1 as a classification outcome.

The default model is consequently an **exploratory positive-versus-unlabelled baseline**, implemented by treating selected unlisted lakes as provisional class 0. It is not a formal positive-unlabelled risk estimator. Contamination in that comparison class can affect both model fitting and apparent false-positive/false-negative counts. Metrics describe reconstruction of this weak target. They are not validated 2024 hazard accuracy or future GLOF probabilities.

The 15 previously excluded PDGL IDs are not reinstated. A 1 km buffer around their approximate decoded ID coordinates quarantines nearby comparison candidates. This exclusion is a screening heuristic. Raw map records in that vicinity remain in the upload, but are excluded from model comparison/scoring unless they are one of the retained known positive matches.

Climate variables were not the direct criteria used to produce these ICIMOD labels. Associations with climate can reflect geography or correlated lake characteristics. Assess their usefulness with the held-out baseline comparisons and specialist feedback rather than interpreting them as proven GLOF triggers.

## Training and test design

The upload contains three fixed spatial folds. Before missing-data checks:

| Held-out fold | Matched PDGL candidates | Unlisted comparisons |
|---|---:|---:|
| 0 | 11 | 282 |
| 1 | 11 | 293 |
| 2 | 10 | 284 |

Each evaluation holds out one fold and trains from the other two. Folds group 30 km terrain blocks in EPSG:32645 and merge groups sharing an older lake ID. Additional training rows sharing a native ERA5 pixel with any test row are removed. Training comparisons are then sampled at up to 3 per positive within each basin. The test fold retains all eligible complete comparisons. Actual training counts therefore differ from a simple 67% random sample and are printed by GEE.

CART has at most 8 leaves and minimum leaf size 3. Random Forest has 100 trees, at most 32 leaves per tree and minimum leaf size 3. Seed: 20261110. These settings are fixed, not selected using test scores. Area-only CART and an all-unlisted prediction provide baselines. There is no additional independent final holdout or hyperparameter search in this version. Adjacent blocks can still share spatial patterns; this is a small exploratory study with only 32 positive candidates before quality filtering.

After evaluation, final models are fitted using all complete eligible positives and the fixed comparison sampling procedure. Screening exports identify which rows were actually used in the final fit, and whether inputs lie within the marginal training ranges. Being inside those ranges does not guarantee joint plausibility or reliable transfer.

## Outputs

- `GLO2024_fold_counts`: actual train/test counts after quality filtering and shared-pixel purging.
- `GLO2024_weak_label_metrics`: per-fold precision, recall, F1 and balanced accuracy for CART, RF and baselines.
- `GLO2024_out_of_fold_predictions`: held-out predictions, with each eligible complete lake tested once.
- `GLO2024_exploratory_screening`: final model outputs for eligible-for-scoring glacier-fed lakes, with in-sample and range flags.
- `GLO2024_model_sensitivity`: held-out baseline, +1 °C air temperature, and +10% precipitation responses. All other predictors are held fixed. These are model sensitivities, not hydraulic flood simulations, causal climate projections or forecasts.
- Optional asset tasks save `glo_2024_cart_weak_v1` and `glo_2024_rf_weak_v1` for reuse.

The rule-text check compares predictions from CART with predictions from its reconstructed tree text. The predeclared expectation is zero mismatches. This tests representation fidelity only. It does not establish physical validity, improve label quality, or replace interviews/specialist evaluation.

## Sources and provenance

- GLO annual inventory, Zenodo v2: https://zenodo.org/records/19370146
- Rawlins et al. (2026), dataset paper: https://essd.copernicus.org/articles/18/5143/2026/
- ICIMOD PDGL metadata: https://rds.icimod.org/metadata/799aab42-e816-4e7d-87bb-8b2147eb6a1a
- ICIMOD report: https://lib.icimod.org/records/p869r-n4132
- Hi-MAG source used as the ID-to-geometry bridge: https://zenodo.org/records/4275164
- NASADEM: https://developers.google.com/earth-engine/datasets/catalog/NASA_NASADEM_HGT_001
- ERA5-Land monthly: https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_MONTHLY_AGGR
- MODIS LST: https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD11A2
- MODIS snow: https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD10A1

GLO is CC BY 4.0 per its source README. Cite the original GLO authors, dataset version, ICIMOD assessment and the GEE raster providers in the report. **GLO_2024_training_provenance.json** contains the 32 crosswalk records, matching scores, exclusion rules, counts and checksums.

Local verification completed: upload read-back, valid geometries, CRS, unique IDs, positive-match uniqueness, excluded-comparison rules, fold group integrity, and JavaScript syntax. Remote Earth Engine execution has not been completed from this session: the available API credentials lack access to your project. Run in your existing Code Editor session. No trained model, metric or rule-consistency result is claimed until that execution completes.
