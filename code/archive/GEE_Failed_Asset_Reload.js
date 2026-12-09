// DIAGNOSTIC ONLY: asset reload verification FAILED on 2026-11-27.
// This is retained to document the abandoned reload/area-swap attempt.
// Do not use its classifications as scientific results.
// Read saved models. This does not retrain or resample anything.
var input=ee.FeatureCollection('projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1');
var stem='projects/deft-manifest-427011-p7/assets/glo2024_reconciled_20261127_fold';
var held=ee.FeatureCollection([0,1,2].map(function(k) {
  return input.filter(ee.Filter.eq('eligible',1)).filter(ee.Filter.eq('fold',k))
    .classify(ee.Classifier.load(stem+k+'_rf'),'RF_saved')
    .classify(ee.Classifier.load(stem+k+'_surrogate'),'surrogate_saved');
})).flatten();
print('Frozen RF, all 891 held-out lakes',held.errorMatrix('match_y','RF_saved',[0,1]));
print('Frozen surrogate versus forest',held.errorMatrix('RF_saved','surrogate_saved',[0,1]));
var A=ee.Feature(input.filter(ee.Filter.eq('lake_uid','GLO_87.29674_28.01237')).first());
var B=ee.Feature(input.filter(ee.Filter.eq('lake_uid','GLO_87.29541_28.00554')).first());
var cases=ee.FeatureCollection([
  A.set('case','observed_A'),B.set('case','observed_B'),
  A.set({case:'A_with_B_log_area',log_area:B.get('log_area')}),
  B.set({case:'B_with_A_log_area',log_area:A.get('log_area')})
]).classify(ee.Classifier.load(stem+'2_rf'),'RF_saved')
  .classify(ee.Classifier.load(stem+'2_surrogate'),'surrogate_saved');
print('Verified real pair and model-only area swaps',cases.select(['case','lake_uid','log_area','RF_saved','surrogate_saved']));
// Export deliberately disabled because the baseline reload check failed.
