// Paste into a new Earth Engine Code Editor script and run.
// Uses the extracted table already in your project. No upload or image extraction.
// Copy the results to your decision log, with the date and any changes to this plan.
var INPUTS = 'projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1';
var RUN_PERMUTATION = false; // After the first run, set true and choose a fold.
var PERMUTATION_FOLD = 0; // Run separately for 0, 1 and 2.
var PERMUTATION_REPEATS = 5;
var SEED = 20261110;
var MIN_LEAF = 3;
var MAX_LEAVES = 8;
var BASINS = ['Koshi', 'Gandaki', 'Karnali'];
var INPUT_NAMES = [
  'log_area', 'elevation_m', 'surround_slope_deg', 'warm_temp_c',
  'annual_precip_mm', 'modis_lst_c', 'modis_snow_freq'
];

var cohort = ee.FeatureCollection(INPUTS)
  .filter(ee.Filter.eq('eligible', 1))
  .filter(ee.Filter.notNull(INPUT_NAMES.concat(['era_cell'])))
  .filter(ee.Filter.gt('area_km2', 0))
  .filter(ee.Filter.gte('surround_slope_deg', 0))
  .filter(ee.Filter.lte('surround_slope_deg', 90))
  .filter(ee.Filter.gte('annual_precip_mm', 0))
  .filter(ee.Filter.gte('modis_snow_freq', 0))
  .filter(ee.Filter.lte('modis_snow_freq', 1));

function trainingFor(test, fold) {
  var testCells = test.aggregate_array('era_cell').distinct();
  var pool = cohort.filter(ee.Filter.neq('fold', fold))
    .filter(ee.Filter.inList('era_cell', testCells).not());
  return ee.FeatureCollection(BASINS.map(function(basin) {
    var rows = pool.filter(ee.Filter.eq('basin', basin));
    var matches = rows.filter(ee.Filter.eq('match_y', 1));
    var unlisted = rows.filter(ee.Filter.eq('match_y', 0))
      .randomColumn('sample_u', SEED, 'uniform', ['lake_uid'])
      .sort('sample_u').limit(matches.size().multiply(3));
    return matches.merge(unlisted);
  })).flatten();
}

function cart(rows, label, inputs, leaves) {
  return ee.Classifier.smileCart(leaves, MIN_LEAF).train({
    features: rows, classProperty: label, inputProperties: inputs
  });
}

function forest(rows) {
  return ee.Classifier.smileRandomForest({
    numberOfTrees: 100, minLeafPopulation: MIN_LEAF, maxNodes: 32, seed: SEED
  }).train({features: rows, classProperty: 'match_y', inputProperties: INPUT_NAMES});
}

function scores(rows, target, prediction, fold) {
  var a = rows.errorMatrix(target, prediction, [0, 1]).array();
  var tn = ee.Number(a.get([0, 0]));
  var fp = ee.Number(a.get([0, 1]));
  var fn = ee.Number(a.get([1, 0]));
  var tp = ee.Number(a.get([1, 1]));
  var n0 = tn.add(fp);
  var n1 = tp.add(fn);
  var pos = tp.divide(n1.max(1));
  var neg = tn.divide(n0.max(1));
  return ee.Feature(null, {
    fold: fold, target: target, prediction: prediction,
    target_0: n0, target_1: n1,
    flags_in_target_0: fp, flags_in_target_1: tp,
    agreement: tp.add(tn).divide(n0.add(n1).max(1)),
    agreement_on_target_1: ee.Algorithms.If(n1.gt(0), pos, null),
    agreement_on_target_0: ee.Algorithms.If(n0.gt(0), neg, null),
    flag_precision: ee.Algorithms.If(tp.add(fp).gt(0), tp.divide(tp.add(fp).max(1)), null),
    balanced_agreement: ee.Algorithms.If(n0.gt(0).and(n1.gt(0)), pos.add(neg).divide(2), null)
  });
}

function shuffled(rows, name, seed) {
  // Shuffle one held-out input among the same held-out rows.
  var ordered = rows.sort('lake_uid').toList(rows.size());
  var values = rows.randomColumn('shuffle_u', seed, 'uniform', ['lake_uid'])
    .sort('shuffle_u').aggregate_array(name);
  return ee.FeatureCollection(ordered.zip(values).map(function(pair) {
    pair = ee.List(pair);
    return ee.Feature(pair.get(0)).set(name, pair.get(1));
  }));
}

function runPermutation(test, rf, fold) {
  var original = test.classify(rf, 'rf_original');
  var changes = INPUT_NAMES.map(function(name, i) {
    var repeats = [];
    for (var k = 0; k < PERMUTATION_REPEATS; k++) {
      var perturbed = shuffled(original, name, SEED + 1000 * fold + 100 * i + k)
        .classify(rf, 'rf_shuffled');
      repeats.push(scores(perturbed, 'rf_original', 'rf_shuffled', fold)
        .set({predictor: name, repetition: k + 1}));
    }
    return ee.FeatureCollection(repeats);
  });
  var detailed = ee.FeatureCollection(changes).flatten();
  var summary = ee.FeatureCollection(INPUT_NAMES.map(function(name) {
    var these = detailed.filter(ee.Filter.eq('predictor', name));
    return ee.Feature(null, {
      predictor: name,
      mean_flag_agreement: these.aggregate_mean('agreement_on_target_1'),
      mean_balanced_agreement: these.aggregate_mean('balanced_agreement'),
      mean_agreement: these.aggregate_mean('agreement')
    });
  }));
  print('Fold ' + (fold + 1) + ' permutation reliance. Lower agreement means more changed RF decisions.',
    summary.sort('mean_agreement'));
  print('Permutation results by repeat', detailed);
}

print('Cohort total and historical matches. Expected 891 and 32.',
  cohort.size(), cohort.filter(ee.Filter.eq('match_y', 1)).size());

if (RUN_PERMUTATION) {
  var permTest = cohort.filter(ee.Filter.eq('fold', PERMUTATION_FOLD));
  runPermutation(permTest, forest(trainingFor(permTest, PERMUTATION_FOLD)), PERMUTATION_FOLD);
} else {
  var folds = [0, 1, 2];
  var foldScores = [];
  var allHeldOut = [];
  folds.forEach(function(fold) {
    var test = cohort.filter(ee.Filter.eq('fold', fold));
    var train = trainingFor(test, fold);
    var originalCart = cart(train, 'match_y', INPUT_NAMES, MAX_LEAVES);
    var rf = forest(train);
    var areaOnly = cart(train, 'match_y', ['log_area'], MAX_LEAVES);
    var areaStump = cart(train, 'match_y', ['log_area'], 2);

    // Fit the surrogate using RF outputs on training lakes only.
    var teacherRows = train.classify(rf, 'rf_teacher');
    var canFit = teacherRows.aggregate_count_distinct('rf_teacher').eq(2);
    var pred = test.classify(originalCart, 'cart_all')
      .classify(areaOnly, 'cart_area')
      .classify(areaStump, 'cart_area_stump')
      .classify(rf, 'rf_original');
    var constant = ee.Number(teacherRows.aggregate_min('rf_teacher'));
    var surrogate = cart(teacherRows, 'rf_teacher', INPUT_NAMES, 4);
    pred = ee.FeatureCollection(ee.Algorithms.If(canFit,
      pred.classify(surrogate, 'rf_surrogate'),
      pred.map(function(f) { return f.set('rf_surrogate', constant); })));
    pred = pred.map(function(f) {
      return f.set({all_unlisted: 0, rf_constant: 0});
    });
    var models = ['cart_all', 'cart_area', 'cart_area_stump', 'rf_original', 'all_unlisted'];
    models.forEach(function(name) { foldScores.push(scores(pred, 'match_y', name, fold + 1)); });
    foldScores.push(scores(pred, 'rf_original', 'rf_surrogate', fold + 1));
    foldScores.push(scores(pred, 'rf_original', 'rf_constant', fold + 1));
    allHeldOut.push(pred);

    print('Round ' + (fold + 1) + ' original CART rules', originalCart.explain().get('tree'));
    print('Round ' + (fold + 1) + ' RF surrogate rules or constant fallback',
      ee.Algorithms.If(canFit, surrogate.explain().get('tree'), constant));
  });
  var pooled = ee.FeatureCollection(allHeldOut).flatten();
  var targets = [
    ['match_y', 'cart_all'], ['match_y', 'cart_area'], ['match_y', 'cart_area_stump'],
    ['match_y', 'rf_original'], ['match_y', 'all_unlisted'],
    ['rf_original', 'rf_surrogate'], ['rf_original', 'rf_constant']
  ];
  var pooledScores = ee.FeatureCollection(targets.map(function(pair) {
    return scores(pooled, pair[0], pair[1], 'pooled');
  }));
  print('Per-round scores. match_y means agreement with the historical list.', ee.FeatureCollection(foldScores));
  print('Pooled scores. rf_original means surrogate fidelity to forest decisions.', pooledScores);
  print('Held-out unlisted flags for specialist case selection',
    pooled.filter(ee.Filter.eq('match_y', 0))
      .filter(ee.Filter.or(ee.Filter.eq('cart_all', 1), ee.Filter.eq('rf_original', 1)))
      .select(['lake_uid', 'latitude', 'longitude', 'area_km2', 'fold', 'cart_all', 'rf_original']));
  Export.table.toDrive({collection: ee.FeatureCollection(foldScores).merge(pooledScores),
    description: 'GLO2024_model_audit_metrics', fileFormat: 'CSV'});
}
