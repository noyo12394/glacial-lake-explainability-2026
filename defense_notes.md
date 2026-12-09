# Ten-minute defense preparation

Use the report's reconciled Earth Engine numbers. These are preparation notes, not a transcript of a presentation that occurred.

## Speaker 1: problem, data, model, reproducibility (five minutes)

0:00–1:00. Explain the decision: which lake to inspect next. Introduce a forest flag as a review recommendation. Explain why an unlisted lake is not necessarily safe.

1:00–2:00. Describe 3,152 outlines, 32 retained historical matches, 859 comparisons, and seven measurements. Point out the historical/current date mismatch and missing dam/glacier measurements.

2:00–3:00. Describe three spatial folds, the climate-cell purge, and training-only 3:1 downsampling. Explain balanced accuracy with the all-unlisted baseline: 96.4% ordinary accuracy but zero historical matches recovered.

3:00–4:00. Show the original and later results. Explain the controlled diagnosis: reversed filter order changed training identities even though cohort counts stayed the same. Restoring the original construction reproduced all archived per-lake predictions. Do not claim to have identified the platform's internal mechanism.

4:00–5:00. Present the main forest result: 17/32 recovered, 45 unlisted flags, 73.9% balanced accuracy. Compare the stump's larger workload and higher recall. Hand over to the explanation question.

## Speaker 2: explanation, failure, robustness, stakeholder evidence (five minutes)

5:00–6:15. Distinguish CART replay from forest faithfulness. Explain the fixed two-part 90% test. Report 48/62 forest flags reproduced, 14 missed, 18 added, 87.6% balanced fidelity, 77.4% flagged-case fidelity. State the failure directly.

6:15–7:30. Compare the three methods. Area has the largest shuffling effect. Short rules omit some features that affect forest decisions. Show the real pair: A flagged, B unflagged, surrogate leaves both unflagged. Explain why this does not prove a physical mechanism.

7:30–8:30. Present the paired growth experiment: 15 to 16 historical matches, 33 to 32 unlisted flags. Explain why all models must be compared within the same 875-lake cohort. Mention size restriction and constructed shifts as sensitivity checks.

8:30–9:30. Summarize the two researchers' requested context: lake history, terrain, weather, settlements and human review. State that format preference and improved comprehension remain unmeasured.

9:30–10:00. Conclude that a readable explanation can be insufficiently faithful. Explain what a reviewer should see: actual model outputs, approximation error, and missing domain evidence.

## Questions to answer without notes

- Why is the 891/891 replay check insufficient for the Random Forest?
- How can 96.4% overall fidelity coexist with failure on flagged cases?
- Why did the two historical runs differ?
- What did the growth experiment actually improve, and by how much?
- What is the comparison lake's known hazard status?
- Why is the saved classifier-asset reload quarantined?
- Which part of the human-usefulness question has real evidence, and which remains unanswered?
- How did AI assist, and which parts must the students independently verify and rewrite?
