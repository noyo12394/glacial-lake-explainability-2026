# Glacial lake screening decision log

Recorded November 11, 2026. Source: team transcript of one joint interview with two engineering researchers. Their work covers flood modeling and remote sensing, and reservoir-release decisions. Entries summarize the discussion. The proposed changes are for the team to confirm.

## 1. Test lake growth first

**Evidence.** Both researchers asked for a lake’s history. One suggested mapping lake area at five-year intervals from around 2000 to 2025. The other emphasized comparing how area and temperature changed over the same period.

**Proposed decision.** Start with percentage area change from 2017 to 2024, using the two area measurements already available for matched lakes. This tests the recommendation on the current study cohort.

**Check.** Run the [paired lake growth script](GEE_2024_Compare_Lake_Growth.js). Compare the area-only Random Forest, the seven-input forest, and the seven-input forest with growth on the same lakes, folds, and training samples. Record how many listed and unlisted lakes have both measurements. Report pooled and per-fold balanced accuracy, listed lakes found, and unlisted lakes flagged. These scores measure agreement with the historical ICIMOD list.

## 2. Show what the slope measurement describes

**Evidence.** One researcher would look first at steeper terrain if the other evidence were limited. They linked steep terrain to the potential for faster downstream flow.

**Proposed decision.** In the next case sheet, label the current predictor as mean slope in the 200 m band around the lake. Show the outlet and surrounding terrain on a map where possible. Dam slope and downstream channel slope would need their own measurements.

**Check.** Ask a reviewer to point to the slope or terrain feature they would inspect first and explain why.

## 3. Check temperature and precipitation histories after the growth test

**Evidence.** The researchers wanted to see whether lake area changed alongside temperature. Precipitation history also came up.

**Proposed decision.** For one or two matched lakes, plot the area measurements beside temperature and precipitation for the available overlapping years. The current model uses climate summaries, so a time series would answer a different question about change through time.

**Check.** Record the years and the climate-grid scale. Describe any changes that occur together as associations.

## 4. Use nearby settlements and human review when discussing consequences

**Evidence.** One researcher would consider the nearest residential area. A participant also said they would use a model flag when it came with lake history, terrain, settlement context, and human verification.

**Proposed decision.** Use settlement information in the case review to discuss potential consequences. Ask a reviewer to verify whether a settlement lies along a plausible downstream flow path and whether the evidence justifies closer inspection.

**Check.** For a flagged lake, record the reviewer’s recommendation and the evidence behind it.

## 5. Collect explanation-format evidence in a follow-up

**Evidence.** The discussion surfaced what reviewers want to know before acting on a flag. Preference between the rule list and the two-lake comparison remains open.

**Proposed decision.** Alternate the order of the two formats across participants. After each format, ask what drove the flag and what they would check next. Ask which format helped after they have seen both. Record each person’s answers separately.

**Check.** Report the individual responses and the number of participants. Keep this group interview as evidence about what information reviewers want.

## 6. Revisit a longer inventory and other regions later

**Evidence.** The researchers suggested longer historical records, Bhutan or other high-altitude regions for comparison, and trying other models.

**Proposed decision.** Treat these as follow-up ideas. A comparison across regions would first need comparable lake measurements and screening labels.
