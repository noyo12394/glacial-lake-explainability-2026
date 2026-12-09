# Why Did the Model Flag This Lake?

Reconciled Explainable AI project package for Ojaswi Joshi and Noyonica Chatterjee, Lehigh University. Experiments reconciled November 27, 2026; report revised December 1, 2026.

Start with the eight-page report/main.pdf, revised with a GLOF background schematic, a data-to-decision pipeline, an accuracy-versus-fidelity count diagram, and a source/period/unit table. The report/revision_notes.txt file records the recovered feedback and the corresponding changes. Editable conference-format source is `report/main.tex`; keep its `tables/` and `figures/` folders alongside it. `report/ai_use.tex` and its PDF document the assisted work. The report is an **AI-assisted author-review draft**, not a claim of independently written student analysis.

## Problem statement

For hydrology and flood researchers deciding which glacial lake to inspect, can a contrastive explanation make a Random Forest review flag understandable without losing fidelity to that model? Test short surrogate rules, input-shuffling reliance, and real observed comparison lakes. Distinguish model behavior from current physical hazard, and examine whether the explanation holds across locations, size restrictions, and constructed climate-input shifts.

The model target is retained membership in a historical ICIMOD list. Unlisted lakes are not verified safe. No future outburst probability is estimated.

## Main findings

- The original and later Earth Engine runs selected different training lakes. A paired filter-order diagnostic reproduced both results. The measured inputs, labels and folds matched for all 891 study lakes.
- Restoring the original cohort construction reproduces **every archived CART, Random Forest and area-stump held-out prediction**.
- The reconciled forest recovers 17/32 historical matches, flags 45 unlisted lakes, and scores 73.94% balanced accuracy.
- The four-leaf surrogate matches 48/62 forest flags. Its balanced fidelity is 87.62%; flag fidelity is 77.42%. Both fail the fixed 90% criteria.
- The matched eight-leaf area-only CART beats the seven-input CART. The area-only stump and forest have different recall/workload trade-offs.
- On the shared 875-lake growth cohort, adding growth changes recovery from 15/32 to 16/32 and unlisted flags from 33 to 32. This is exploratory, not a strong improvement claim.
- The three explanation methods have actually been computed. The closest observed foil exposes a forest flag missed by the surrogate.
- The group interview establishes information needs. Format preference and improved comprehension have not been measured.

## Which files are authoritative?

`data/reconciled/*predictions_complete.csv` contains the primary per-lake outputs. `results/gee/pooled_metrics.csv` independently reconstructs all reported counts from those records. `results/gee/report_statistics.json` records validation outcomes. The base predictions exactly match the original export in `data/archive/`.

Three rows in a repeated raw aggregate export disagreed with its per-lake records. They are preserved and identified in `results/gee/aggregation_discrepancies.csv`; they are not used as report authorities. Explicit export selectors fixed a separate omission of growth and replay-check fields.

`results/gee/sampling_diagnosis.csv` records the changed training identities. `data/reconciled/*training.csv` records the actual primary training samples. `results/input_snapshot_comparison.json` records the old/current measurement comparison. Source provenance and the original interview log are in `data/provenance/`.

The six Earth Engine classifier-asset export tasks completed, **but reload verification did not reproduce the validated predictions**. They are quarantined. Do not use those assets for new scientific claims or for an area-swap demonstration. This failure is recorded in `data/provenance/asset_reload_check.json`. The valid contrast uses the reconciled per-lake records, not the failed asset reload.

## Reproduce the report without running Earth Engine

Use Python 3.11 and `requirements.txt` in an isolated environment. The primary summary uses the included frozen exports; it does not call the cloud.

```bash
python code/summarize_gee.py
python code/make_report_tables.py
python code/make_explanatory_diagrams.py
cd report
tectonic main.tex
tectonic ai_use.tex
```

The summary checks unique lake IDs, source-prediction agreement, train/test lake and climate-cell separation, spatial-block separation, confusion-count reconciliation, and the 891/891 CART representation check. It writes the report figures, all 62 observed contrast pairs, and the selected case.

## Re-run the primary Earth Engine study

`code/GEE_Reconciled_Study.js` is the canonical source. It loads the existing extracted input asset, applies validity filters before eligibility, and keeps training settings fixed. Do not rearrange the cohort computation and assume a fixed seed preserves the selected lake identities. Compare the exported training manifests if changing the code.

The first complete run was captured at:

https://code.earthengine.google.com/93e1aefdfb588195f2da4eb62df350af

The input snapshot was captured at:

https://code.earthengine.google.com/5778e5073f151aea7aa90e8e0a711185

The delivered source includes explicit CSV selectors added after that first run. It disables classifier-asset export because the reload check failed. Existing source input assets are not overwritten. Never merge a different sampled run's explanation scores into the primary table.

## Supplementary local implementation

`code/run_analysis.py` is a separate scikit-learn implementation with explicit SHA256-based comparison sampling. It is **not a SMILE replication**, and its results must not be mixed with the primary Earth Engine results. It runs all cohorts, three explanation methods, and constructed shifts. It saves local fitted models in `models/`, selected IDs, and a version manifest. The supplementary code checks repeated RF fits and input-order-invariant sampling.

```bash
python code/run_analysis.py
```

The separate implementation helps show how backend and sampling choices affect conclusions; it is not a replacement chosen because of a favorable score.

## Remaining human work

1. Independently review and rewrite the report's analysis in the team's own words. The supplied course brief states: **“Not allowed: AI-written analysis or report text.”** Do not submit this assisted draft as independently authored work.
2. Use `stakeholder_followup.md` if making claims about format preference or improved comprehension. Do not invent responses; otherwise retain H3 as unassessed and discuss qualitative needs only.
3. Check the course's current submission page for upload mechanics and the exact conference template. The provided brief calls for 6–8 pages, code with README, a decision log, a 1–2 page AI-use reflection, and a ten-minute oral defense.
4. Use `defense_notes.md` to prepare the two five-minute speaking parts. Each speaker should understand the experiment rather than memorize the assisted wording.

## Sources and reuse

GLO dataset v2: https://doi.org/10.5281/zenodo.19370146 (CC BY 4.0). ICIMOD assessment: https://doi.org/10.53055/ICIMOD.773. Hi-MAG inventory: https://doi.org/10.5281/zenodo.4275164. Raster sources and measurement definitions are recorded in the report and provenance files. Derived historical matches are automated geometric candidates, not specialist-validated labels. No original interview quotations are fabricated or redistributed.

## December 1 reader-clarity revision

The report uses listed lakes for the matched study group, surrogate for the tree imitating the forest, and flag fidelity for its agreement on forest flags. Results lead with 62 forest inspections versus 164 CART inspections for 17 listed lakes found by each. Section 12 collects the interpretation limits. The report revision notes map all nine requested fixes to the changes. The table and explanatory-diagram generators accept LAKE_REPORT_DIR to write into a separate build folder.

The subsequent domain-grounding revision restores an explicit ICIMOD benchmark, adds Table 8 comparing criteria with all three methods, names their disagreements in Section 7.4, and verifies the branch placement in Lake A's surrogate. The report remains eight pages, with five figures and eight tables.

## December 8 reproduction-gate repair and completed variants

Task A and Task B are complete. The replacement script and export processor are in `results/dec8_repair/`. The script checks complete per-lake records from a single evaluated snapshot and exports those exact validated records. The original scientific construction, sampling seeds, model settings and 90% pass marks are retained.

The cloud base gate passed with every one of the 891 archived forest decisions and the original training IDs reproduced. All twenty registered variants completed; all 21 CSV exports were downloaded and locally validated. Results are in `results/dec8_repair/analysis/`: metrics, min/median/max/mean/SD summaries, surrogate conditions, dot plot, and 21 prediction/training files. Two of twenty surrogates pass both original 90% marks; seven-input CART beats area-only CART in seven runs, and the area stump reaches or exceeds forest balanced accuracy in eighteen. These supplementary outputs do not alter the original base-run report.

Fifteen gate regression checks passed. Independent recomputation verified the model counts, balanced accuracy and summary statistics for every run. The plot was visually inspected. See `START_HERE_DEC8_REPAIR.txt`, `RUN_INSTRUCTIONS.txt`, `repair_validation.json`, `repaired_cloud_gate_observed.json`, and `export_provenance.json` in the repair folder for execution evidence. The earlier failed aggregate output is preserved; its platform-level cause is not established. `file_manifest.json` describes the current package, with the original manifest preserved as `results/dec8_repair/original_core_file_manifest.json`.
