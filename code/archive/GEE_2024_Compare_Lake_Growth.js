// Run this in a new Earth Engine script using the completed input asset.
// Compare three forests on identical lakes, spatial folds and training samples.
// The target is membership in the retained historical ICIMOD list.
var INPUTS_ASSET = 'projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1';
var SEED = 20261110;
var BASINS = ['Koshi', 'Gandaki', 'Karnali'];
var ORIGINAL = [
  'log_area', 'elevation_m', 'surround_slope_deg', 'warm_temp_c',
  'annual_precip_mm', 'modis_lst_c', 'modis_snow_freq'
];
var GROWTH = 'area_change_pct_2017_2024';
var MODELS = [
  {name: 'RF_area_only', predictors: ['log_area']},
  {name: 'RF_original_7', predictors: ORIGINAL},
  {name: 'RF_original_7_plus_growth', predictors: ORIGINAL.concat([GROWTH])}
];

var eligible = ee.FeatureCollection(INPUTS_ASSET)
  .filter(ee.Filter.eq('eligible', 1))
  .filter(ee.Filter.notNull(ORIGINAL.concat(['era_cell'])))
  .filter(ee.Filter.gt('area_km2', 0))
  .filter(ee.Filter.gte('surround_slope_deg', 0))
  .filter(ee.Filter.lte('surround_slope_deg', 90))
  .filter(ee.Filter.gte('annual_precip_mm', 0))
  .filter(ee.Filter.gte('modis_snow_freq', 0))
  .filter(ee.Filter.lte('modis_snow_freq', 1));

// Compare models on the shared subset with measured areas in both years.
var paired = eligible.filter(ee.Filter.notNull(['area2017']))
  .filter(ee.Filter.gt('area2017', 0))
  .map(function(f) {
    var change = ee.Number(f.get('area_km2'))
      .divide(f.get('area2017')).subtract(1).multiply(100);
    return f.set(GROWTH, change);
  });

print('Original eligible rows by historical label', eligible.aggregate_histogram('match_y'));
print('Comparison rows with measured areas in both years', paired.aggregate_histogram('match_y'));

function trainingSample(pool) {
  return ee.FeatureCollection(BASINS.map(function(basin) {
    var here = pool.filter(ee.Filter.eq('basin', basin));
    var matches = here.filter(ee.Filter.eq('match_y', 1));
    var comparisons = here.filter(ee.Filter.eq('match_y', 0))
      .randomColumn('sample_u', SEED, 'uniform', ['lake_uid'])
      .sort('sample_u').limit(matches.size().multiply(3));
    return matches.merge(comparisons);
  })).flatten();
}

var folds = [0, 1, 2].map(function(fold) {
  var test = paired.filter(ee.Filter.eq('fold', fold));
  var testCells = test.aggregate_array('era_cell').distinct();
  var pool = paired.filter(ee.Filter.neq('fold', fold))
    .filter(ee.Filter.inList('era_cell', testCells).not());
  return {id: fold, train: trainingSample(pool), test: test};
});

var foldCounts = ee.FeatureCollection(folds.map(function(fold) {
  return ee.Feature(null, {
    fold: fold.id,
    train_matches: fold.train.filter(ee.Filter.eq('match_y', 1)).size(),
    train_comparisons: fold.train.filter(ee.Filter.eq('match_y', 0)).size(),
    test_matches: fold.test.filter(ee.Filter.eq('match_y', 1)).size(),
    test_comparisons: fold.test.filter(ee.Filter.eq('match_y', 0)).size()
  });
}));
print('Shared train and test counts', foldCounts);

function summarize(predictions, name, fold) {
  var matches = predictions.filter(ee.Filter.eq('match_y', 1));
  var comparisons = predictions.filter(ee.Filter.eq('match_y', 0));
  var tp = matches.filter(ee.Filter.eq('prediction', 1)).size();
  var fp = comparisons.filter(ee.Filter.eq('prediction', 1)).size();
  var tn = comparisons.size().subtract(fp);
  var fn = matches.size().subtract(tp);
  var recall = tp.divide(matches.size().max(1));
  var specificity = tn.divide(comparisons.size().max(1));
  return ee.Feature(null, {
    model: name,
    test_fold: fold,
    n: predictions.size(),
    tn: tn, fp: fp, fn: fn, tp: tp,
    matches_recovered: tp,
    unlisted_flagged: fp,
    recall: ee.Algorithms.If(matches.size().gt(0), recall, null),
    precision: ee.Algorithms.If(tp.add(fp).gt(0), tp.divide(tp.add(fp).max(1)), null),
    balanced_accuracy: ee.Algorithms.If(
      matches.size().gt(0).and(comparisons.size().gt(0)),
      recall.add(specificity).divide(2),
      null
    )
  });
}

foldCounts.evaluate(function(result, error) {
  if (error) {
    print('Could not read the comparison cohort', error);
    return;
  }
  var usable = result.features.filter(function(f) {
    return f.properties.train_matches > 0 && f.properties.train_comparisons > 0 &&
      f.properties.test_matches + f.properties.test_comparisons > 0;
  }).map(function(f) { return f.properties.fold; });
  if (usable.length === 0) {
    print('This comparison needs at least one fold with both training classes.');
    return;
  }
  print('Folds evaluated for all three models', usable);

  var pooledRows = [];
  var foldRows = [];
  MODELS.forEach(function(model) {
    var perFold = folds.filter(function(fold) {
      return usable.indexOf(fold.id) !== -1;
    }).map(function(fold) {
      var forest = ee.Classifier.smileRandomForest({
        numberOfTrees: 100,
        minLeafPopulation: 3,
        maxNodes: 32,
        seed: SEED
      }).train({
        features: fold.train,
        classProperty: 'match_y',
        inputProperties: model.predictors
      });
      var predictions = fold.test.classify(forest, 'prediction');
      foldRows.push(summarize(predictions, model.name, String(fold.id)));
      return predictions;
    });
    var pooled = ee.FeatureCollection(perFold).flatten();
    pooledRows.push(summarize(pooled, model.name, 'pooled'));
    print(model.name + ' pooled held-out matrix',
      pooled.errorMatrix('match_y', 'prediction', [0, 1]));
  });

  var pooledMetrics = ee.FeatureCollection(pooledRows);
  print('Compare these three pooled rows on the same lakes', pooledMetrics);
  print('Metrics by fold', ee.FeatureCollection(foldRows));
  Export.table.toDrive({
    collection: pooledMetrics.merge(ee.FeatureCollection(foldRows)),
    description: 'GLO2024_paired_lake_growth_comparison',
    fileFormat: 'CSV'
  });
});
