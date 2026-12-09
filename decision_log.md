# Project decision log

## November 11: stakeholder evidence already recorded

One joint interview with two engineering researchers requested lake-area histories, weather and terrain context, downstream settlement information, and human verification. The original evidence summary is preserved in `data/provenance/Glacial_Lake_Interview_Decision_Log.md`. It does not establish a preferred explanation format.

## November 27: trace the conflicting results

Retrieved the original three-fold metrics, 891 per-lake predictions, fold counts, and later model audit. The earlier 17/32 forest recovery was supported by its archived CSV, not a transcription error. Exported the current 3,152-row input asset and matched all 891 historical study rows. Seven inputs, labels, folds, climate-cell IDs, basins, and current/available older areas matched within documented floating-point tolerance.

## November 27: controlled sampling diagnosis

Executed both filter orders in one Earth Engine diagnostic. Validity-before-eligibility reproduced the original confusion matrices; eligibility-before-validity reproduced the later audit. Changed training identities per draw were 37, 42 and 40 across the three folds. Repeating a forest fit on each fixed sample produced zero disagreements. The underlying platform mechanism was not established. Conclusion: the executed training draws changed, so the two runs must not be combined as if they used one fitted model.

## November 27: choose the primary analysis

Retained the original proposal settings and cohort construction rather than choosing whichever result looked best. The reconciled forest, CART and stump match every original per-lake prediction. Exported the actual training identities and input snapshots. Kept both historical runs in the archive. Independently recomputed report scores from per-lake records.

## November 27: export integrity

Explicit CSV selectors preserve columns absent from a heterogeneous collection's first record. A second aggregate export had three inconsistent rows. Preserved the raw data, recorded every discrepancy, and used independent integer counts from complete per-lake records for all report tables. The explanation permutation and shift rows passed their cohort/target-count checks.

## November 27: three explanation methods

Computed the four-leaf surrogate, five repeated input shuffles per feature and fold, and observed nearest opposite-decision foils in the same basin and held-out fold. Selected the closest pair by the declared training-standardized distance rule. It exposes a forest flag missed by the surrogate. Do not claim that all differences between two observed lakes are causal drivers.

## November 27: preserve the failed faithfulness result

The reconciled surrogate reproduces 48/62 forest flags and fails both original 90% criteria. Retained these thresholds after failure. Kept the 891/891 CART rule replay as a distinct representation check. Do not use overall agreement to replace balanced and flagged-case fidelity.

## November 27: growth and robustness

Compared area-only, seven-input and growth forests on the same 875 paired lakes and training samples within that experiment. Growth adds one historical match and removes one unlisted flag. Repeated the study on 705 lakes at least 0.02 km² and applied fixed +1°C air-temperature and +10% precipitation shifts to the base model. These are exploratory sensitivity checks; they do not model future GLOFs.

## November 27: asset reload failed

Six classifier-asset exports completed, but loaded-asset predictions did not reproduce the validated baseline. A schema check returned the seven intended predictors. Custom output names also were not preserved in an attempted reload. No mechanism was established. Quarantined these assets and disabled their use for the proposed area-swap demonstration. Retained the diagnosis and source, and did not publish a false successful reload result. A separate local implementation has saved models and repeated-fit checks but remains explicitly supplementary.

## November 27: report and authorship

Prepared an AI-assisted LaTeX working draft with the problem statement, hypotheses, data, model protocol, three explanation methods, actual results, failed explanations, robustness, stakeholder evidence and limitations. The supplied brief prohibits AI-written analysis/report text. The team must independently verify and rewrite its submitted analysis and accurately describe the substantial assistance.

## Open evidence

No controlled individual explanation-format follow-up has been performed in this session. H3 remains unassessed. No preference, comprehension score, consent record, quote, causal lake mechanism, validated current hazard label, or future outburst probability has been invented.

## November 28: revise the report for a new reader

Recovered the November 11 peer critique transmitted by Ojaswi and the user's PDF annotations from the earlier project chat. The original professor-feedback screenshot is no longer available at its temporary path, so no verbatim comments are attributed to Professor Parv. The revision starts with GLOF background, defines the model and explanation terms, restores the data/model/stakeholder/decision pipeline, and adds a seven-input source/period/unit/meaning table. It keeps the original hypotheses and pass marks explicit and distinguishes the joint interview from the unmeasured controlled format test. It corrects the MODIS snow period to May-November and keeps June-September for surface temperature. Three vector diagrams were added; duplicate score charts and detailed debugging were shortened while preserving the diagnostic record in the package. The main report remains within eight pages. Numbers and model outcomes were not changed by this editorial revision.

## December 1: requested disclosure wording

Replaced the selected report paragraph with a short statement about selected Earth Engine debugging questions and related-literature review, with remaining AI-use details explicitly pending author completion. The separate factual process record remains available. The report is still eight pages; extracted text on pages 1–7 is unchanged. Page 8 was rendered and visually checked.

## December 1: remove the first-page draft-status note

Removed the selected first-page note at the authors’ request. Kept the requested short AI-use paragraph on page 8, with further disclosure pending author completion. Regenerated and visually inspected all eight report pages. No model results or numerical tables changed.

## December 1: revise for a reader with no background

Applied all nine reader-clarity requests. Added Nepal and the transboundary river-system context early; standardized report terminology; removed reconciled; shortened the abstract; emphasized total inspection counts; grouped interpretation caveats in Section 12; explained the coincident 96.4 percent scores; and tied Lake A to its own surrogate cutoff. Verified the four listed candidates removed by climate-cell separation in each round and the seven-input target for the paired-years surrogate. Definitions precede Table 1. Rendered and visually inspected the report and reran the independent package verification against the preserved frozen data. The requested AI-use wording and first-page note removal are retained.

## December 1: restore domain grounding and explicit disagreements

Restored the model-should-learn benchmark and checked the three explanation methods against ICIMOD's lake, dam, glacier, and surrounding-terrain criteria in a new Table 8. Verified the source criteria against section 3.5.1 and Figure 3.2. Made the Section 7.4 disagreements and scope differences explicit. Checked the exported surrogate rules: all three base surrogates use area, none uses elevation or surrounding slope, and round 2 uses precipitation. Verified that round 3's node 2 is a terminal unflagged leaf below the area cutoff; its temperature split is under node 3 on the larger-lake branch. The report remains eight pages and no computational result was changed.

## December 8: repair validation and record transport

The reported missing model is Task B, which stopped at the original-sample gate on December 3. Retained the raw failed result, including its conflicting pooled and per-fold counts. Replaced the separate aggregate arrays and independent gate totals with complete per-lake records grouped by fold. Gate comparisons, training manifests and counts now come from those records. Exports freeze the validated records rather than refitting during export. The original validity-before-eligibility cohort, sampling construction, forest seed, model settings, twenty pre-registered sampling seeds and 90% pass marks are unchanged. Added record integrity and leakage checks for every variant. Offline regression fixtures pass; they are not new model fits or sampling results. Fresh cloud verification remains pending because the local API lacks serviceusage.services.use and the Code Editor requests sign-in. No root cause for the earlier inconsistent cloud result is asserted.

### December 8 execution completed

Authenticated Code Editor execution of the repaired script passed the base gate: 891 lakes, 32 listed, 17 found, 62 flags, 48 reproduced, 14 missed, 18 extra, zero per-lake forest mismatches and matching base training identities. All twenty pre-registered seeds were then evaluated sequentially and passed input, identity and leakage checks. Submitted and completed all 21 Drive export tasks, downloaded every raw CSV, and validated all runs locally before writing results. Independent recomputation checked per-run model counts, balanced accuracy and summary statistics. The dot plot was visually inspected. Both 90% criteria are met in 2/20 variants. Seven-input CART beats area-only CART in 7/20; stump balanced accuracy reaches or exceeds forest in 18/20. The earlier failed aggregates remain preserved without a claimed platform-level mechanism. No archived data, reports, model settings, sharing, IAM or credentials were changed.
