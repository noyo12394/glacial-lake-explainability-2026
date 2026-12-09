// GLO 2024 + retained historical ICIMOD PDGL matches.
// Upload GLO_2024_with_ICIMOD_matches.zip as a SHAPEFILE TABLE.
// This is an EXPLORATORY WEAK-LABEL membership model, not a GLOF forecast.
// 1 = retained historical PDGL geometric match; 0 = unlisted comparison.
// Class 0 does not mean confirmed safe. review_y remains -1 for every row.

// RUN 1: EXTRACT -> Tasks -> Run the asset export -> wait for COMPLETED.
// RUN 2: change STAGE to TRAIN -> Run. No new upload is needed.
var STAGE = 'EXTRACT'; // 'EXTRACT' or 'TRAIN'
var LAKE_ASSET = 'projects/deft-manifest-427011-p7/assets/GLO_2024_with_ICIMOD_matches';
var INPUTS_ASSET = 'projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1';
var CART_ASSET = 'projects/deft-manifest-427011-p7/assets/glo_2024_cart_weak_v1';
var RF_ASSET = 'projects/deft-manifest-427011-p7/assets/glo_2024_rf_weak_v1';

// Fixed before seeing model results. No hyperparameter tuning on test folds.
var SEED = 20261110;
var MAX_LEAVES = 8;
var MIN_LEAF = 3;
var COMPARISONS_PER_POSITIVE = 3; // Downsample training comparisons only.
var PREDICTORS = [
  'log_area', 'elevation_m', 'surround_slope_deg',
  'warm_temp_c', 'annual_precip_mm', 'modis_lst_c', 'modis_snow_freq'
];
var BASINS = ['Koshi', 'Gandaki', 'Karnali'];
var raw = ee.FeatureCollection(LAKE_ASSET);

Map.setOptions('SATELLITE');
Map.centerObject(raw, 7);
Map.addLayer(raw.style({color: '999999', fillColor: '99999922', width: 1}),
  {}, '2024 lake inventory', false);
Map.addLayer(raw.filter(ee.Filter.eq('match_y', 1)).style({
  color: 'ff3030', fillColor: 'ff303066', width: 2
}), {}, 'Retained historical ICIMOD matches');
print('TARGET: historical retained-PDGL membership, using observations through 2024.');
print('Evaluation below measures weak-label reconstruction, not 2024 hazard or future GLOFs.');
print('Raw records / retained matches / eligible weak-label cohort: expected 3152 / 32 / 891',
  raw.size(), raw.filter(ee.Filter.eq('match_y', 1)).size(),
  raw.filter(ee.Filter.eq('eligible', 1)).size());

function asPoint(f) {
  return ee.Feature(ee.Geometry.Point([
    f.get('longitude'), f.get('latitude')
  ]), f.toDictionary());
}

function extractInputs() {
  // Static terrain: NASADEM is reprocessed SRTM, primarily a 2000 surface.
  // Do not describe these elevations as measured in 2024.
  var dem = ee.Image('NASA/NASADEM_HGT/001').select('elevation');
  var terrain = dem.rename('elevation_m')
    .addBands(ee.Terrain.slope(dem).rename('surround_slope_deg'));
  var rings = raw.map(function(f) {
    var g = f.geometry();
    return ee.Feature(g.buffer(200, 10).difference(g, 10), f.toDictionary())
      .set('log_area', ee.Number(f.get('area_km2')).log());
  });
  var withTerrain = terrain.reduceRegions({
    collection: rings,
    reducer: ee.Reducer.mean().forEachBand(terrain),
    crs: dem.projection(), scale: dem.projection().nominalScale(),
    tileScale: 4, maxPixelsPerRegion: 1000000
  });

  // MODIS contextual surface temperature, 2024 June-September.
  // Scale 0.02 K; retain good mandatory QA, good data QA, LST error <=2 K.
  var lstSource = ee.ImageCollection('MODIS/061/MOD11A2')
    .filterDate('2024-01-01', '2025-01-01')
    .filter(ee.Filter.calendarRange(6, 9, 'month'));
  var lstProjection = ee.Image(lstSource.first()).select('LST_Day_1km').projection();
  var lstClean = lstSource.map(function(im) {
    var q = im.select('QC_Day');
    var good = q.bitwiseAnd(3).eq(0)
      .and(q.rightShift(2).bitwiseAnd(3).eq(0))
      .and(q.rightShift(6).bitwiseAnd(3).lte(1));
    var rawLst = im.select('LST_Day_1km');
    return rawLst.multiply(0.02).subtract(273.15)
      .updateMask(good.and(rawLst.gt(0))).rename('modis_lst_c');
  });
  var lstSummary = lstClean.mean().rename('modis_lst_c')
    .addBands(lstClean.count().rename('modis_lst_n'));

  // MODIS snow-detection frequency among valid observations, May-November.
  // Mask poor QA, non-physical codes, and pixels flagged as inland water.
  // This is not catchment snow-water equivalent or a melt-volume measurement.
  var snowSource = ee.ImageCollection('MODIS/061/MOD10A1')
    .filterDate('2024-05-01', '2024-12-01');
  var snowProjection = ee.Image(snowSource.first()).select('NDSI_Snow_Cover').projection();
  var snowClean = snowSource.map(function(im) {
    var s = im.select('NDSI_Snow_Cover');
    var good = im.select('NDSI_Snow_Cover_Basic_QA').lte(1)
      .and(im.select('NDSI_Snow_Cover_Algorithm_Flags_QA').bitwiseAnd(1).eq(0))
      .and(s.gte(0)).and(s.lte(100));
    return s.gt(0).toFloat().updateMask(good).rename('modis_snow_freq');
  });
  var snowSummary = snowClean.mean().rename('modis_snow_freq')
    .addBands(snowClean.count().rename('modis_snow_n'));

  // Both MODIS products summarize the same 2 km neighborhood around the
  // within-lake representative point. This neighborhood is not a watershed.
  var neighborhoods = withTerrain.map(function(f) {
    return ee.Feature(asPoint(f).geometry().buffer(2000, 20), f.toDictionary());
  });
  var withLst = lstSummary.reduceRegions({
    collection: neighborhoods,
    reducer: ee.Reducer.mean().forEachBand(lstSummary),
    crs: lstProjection, scale: lstProjection.nominalScale(), tileScale: 4
  });
  var withSnow = snowSummary.reduceRegions({
    collection: withLst,
    reducer: ee.Reducer.mean().forEachBand(snowSummary),
    crs: snowProjection, scale: snowProjection.nominalScale(), tileScale: 4
  });

  // ERA5-Land 2015-2024 climate context, ending in the inventory year.
  // Flow bands are monthly TOTALS. Sum precipitation / 10 years * 1000 mm/m.
  // Temperature is a mean of June-September monthly means, converted K -> C.
  var era = ee.ImageCollection('ECMWF/ERA5_LAND/MONTHLY_AGGR')
    .filterDate('2015-01-01', '2025-01-01');
  var eraProjection = ee.Image(era.first()).select('temperature_2m').projection();
  var warm = era.filter(ee.Filter.calendarRange(6, 9, 'month'))
    .select('temperature_2m').mean().subtract(273.15).rename('warm_temp_c');
  var rain = era.select('total_precipitation_sum').sum()
    .divide(10).multiply(1000).rename('annual_precip_mm');
  var eraCells = ee.Image.pixelCoordinates(eraProjection).rename(['era_col','era_row']);
  var climate = warm.addBands(rain).addBands(eraCells);
  var withClimate = climate.reduceRegions({
    collection: withSnow.map(asPoint),
    reducer: ee.Reducer.first().forEachBand(climate),
    crs: eraProjection, scale: eraProjection.nominalScale(), tileScale: 4
  });
  var inputs = withClimate.map(function(f) {
    var key = ee.Number(f.get('era_col')).format('%.6f').cat('_')
      .cat(ee.Number(f.get('era_row')).format('%.6f'));
    return f.set({era_cell: key, climate_start: 2015, climate_end: 2024});
  });
  print('ERA5 monthly images: expected 120', era.size());
  print('MODIS LST composites / snow daily images', lstSource.size(), snowSource.size());
  print('Run the batch export in Tasks; it creates the saved input table.');
  print('Wait for COMPLETED, change STAGE to TRAIN, then click Run again.');
  Export.table.toAsset({
    collection: inputs,
    description: 'GLO_2024_extract_inputs_v1',
    assetId: INPUTS_ASSET
  });
}

function metrics(fc, predictedProperty, modelName, fold) {
  var pos = fc.filter(ee.Filter.eq('match_y', 1));
  var unlisted = fc.filter(ee.Filter.eq('match_y', 0));
  var tp = pos.filter(ee.Filter.eq(predictedProperty, 1)).size();
  var fn = pos.filter(ee.Filter.eq(predictedProperty, 0)).size();
  var fp = unlisted.filter(ee.Filter.eq(predictedProperty, 1)).size();
  var tn = unlisted.filter(ee.Filter.eq(predictedProperty, 0)).size();
  var recall = ee.Number(tp).divide(pos.size().max(1));
  var specificity = ee.Number(tn).divide(unlisted.size().max(1));
  return ee.Feature(null, {
    model: modelName, fold: fold, n: fc.size(),
    retained_pdgl_n: pos.size(), unlisted_n: unlisted.size(),
    tp: tp, fn: fn, fp: fp, tn: tn,
    recall: recall, precision: ee.Number(tp).divide(ee.Number(tp).add(fp).max(1)),
    f1: ee.Number(tp).multiply(2)
      .divide(ee.Number(tp).multiply(2).add(fp).add(fn).max(1)),
    balanced_accuracy: recall.add(specificity).divide(2),
    target: 'retained_historical_PDGL_match_vs_unlisted',
    limitation: 'weak-label reconstruction; NOT GLOF occurrence or 2024 hazard accuracy'
  });
}

function balancedTraining(pool) {
  // Match the training comparison count to each basin's positive count.
  // Test folds retain ALL eligible complete rows, not a balanced test subset.
  var pieces = BASINS.map(function(basin) {
    var here = pool.filter(ee.Filter.eq('basin', basin));
    var p = here.filter(ee.Filter.eq('match_y', 1));
    var u = here.filter(ee.Filter.eq('match_y', 0))
      .randomColumn('sample_u', SEED, 'uniform', ['lake_uid'])
      .sort('sample_u').limit(p.size().multiply(COMPARISONS_PER_POSITIVE));
    return p.merge(u);
  });
  return ee.FeatureCollection(pieces).flatten();
}

function fitCart(training, predictors, leaves) {
  return ee.Classifier.smileCart(leaves, MIN_LEAF).train({
    features: training, classProperty: 'match_y', inputProperties: predictors
  });
}
function fitForest(training) {
  return ee.Classifier.smileRandomForest({
    numberOfTrees: 100, minLeafPopulation: MIN_LEAF,
    maxNodes: 32, seed: SEED
  }).train({features: training, classProperty: 'match_y', inputProperties: PREDICTORS});
}

function trainAndEvaluate() {
  var table = ee.FeatureCollection(INPUTS_ASSET);
  // Never replace missing remote-sensing data with zero or a class-informed mean.
  var complete = table.filter(ee.Filter.notNull(PREDICTORS.concat(['era_cell'])))
    .filter(ee.Filter.gt('area_km2', 0))
    .filter(ee.Filter.gte('surround_slope_deg', 0))
    .filter(ee.Filter.lte('surround_slope_deg', 90))
    .filter(ee.Filter.gte('annual_precip_mm', 0))
    .filter(ee.Filter.gte('modis_snow_freq', 0))
    .filter(ee.Filter.lte('modis_snow_freq', 1));
  var cohort = complete.filter(ee.Filter.eq('eligible', 1));
  print('Input rows / complete rows / eligible complete rows', table.size(), complete.size(), cohort.size());
  print('Missing/invalid-input eligible rows', table.filter(ee.Filter.eq('eligible', 1)).size().subtract(cohort.size()));
  print('Complete retained PDGL count: inspect any shortfall from 32',
    cohort.filter(ee.Filter.eq('match_y', 1)).size());
  print('Model predictors (labels, IDs and location are excluded)', PREDICTORS);

  var jobs = [0, 1, 2].map(function(fold) {
    var test = cohort.filter(ee.Filter.eq('fold', fold));
    // Additional purge: do not train on the same native ERA5 pixel as any
    // test row. Spatial blocks alone can share pixels near their borders.
    var testCells = test.aggregate_array('era_cell').distinct();
    var pool = cohort.filter(ee.Filter.neq('fold', fold))
      .filter(ee.Filter.inList('era_cell', testCells).not());
    var training = balancedTraining(pool);
    return {fold: fold, testing: test, training: training, pool: pool};
  });
  var checks = ee.FeatureCollection(jobs.map(function(j) {
    return ee.Feature(null, {
      fold: j.fold,
      train_positive: j.training.filter(ee.Filter.eq('match_y', 1)).size(),
      train_unlisted: j.training.filter(ee.Filter.eq('match_y', 0)).size(),
      test_positive: j.testing.filter(ee.Filter.eq('match_y', 1)).size(),
      test_unlisted: j.testing.filter(ee.Filter.eq('match_y', 0)).size(),
      train_pool_after_era_cell_purge: j.pool.size()
    });
  }));
  print('Three spatial-fold counts, after missing-data filtering and pixel purge', checks);
  checks.evaluate(function(result, error) {
    if (error) { print('Input-table check failed', error); return; }
    var invalid = result.features.some(function(f) {
      var p = f.properties;
      return p.train_positive < 5 || p.train_unlisted < 5 || p.test_positive < 2 || p.test_unlisted < 5;
    });
    if (invalid) {
      print('STOP: at least one fold has too few examples after extraction/pixel purge. Review the counts before fitting.');
      return;
    }
    runModels(jobs, cohort, complete, checks);
  });
}

function runModels(jobs, cohort, complete, checks) {
  var rows = [], heldOut = [], scenarioCollections = [];
  // Predeclared explanation check: the CART exported rule text should reproduce
  // the original CART classifications exactly. This is representation fidelity,
  // not proof that ICIMOD flags or physical flood mechanisms are correct.
  print('Predeclared rule-text check: expected mismatch count = 0 on held-out rows.');
  jobs.forEach(function(j) {
    var cart = fitCart(j.training, PREDICTORS, MAX_LEAVES);
    var forest = fitForest(j.training);
    var areaOnly = fitCart(j.training, ['log_area'], 2);
    var pred = j.testing.classify(cart, 'cart_class')
      .classify(forest, 'rf_class').classify(areaOnly, 'area_class')
      .map(function(f) { return f.set({test_fold: j.fold, majority_class: 0}); });
    rows.push(metrics(pred, 'cart_class', 'CART', j.fold));
    rows.push(metrics(pred, 'rf_class', 'RandomForest', j.fold));
    rows.push(metrics(pred, 'area_class', 'AreaOnly', j.fold));
    rows.push(metrics(pred, 'majority_class', 'AllUnlistedBaseline', j.fold));
    heldOut.push(pred);
    print('CART explanation, spatial fold ' + j.fold, cart.explain());
    print('RF global impurity importance, spatial fold ' + j.fold, forest.explain().get('importance'));
    print('CART confusion matrix, fold ' + j.fold + ': rows observed, columns predicted [0,1]',
      pred.errorMatrix('match_y', 'cart_class', [0, 1]));

    // Optional representation check is isolated from the rest of the pipeline.
    // No score is fabricated if the backend cannot reconstruct its rule format.
    cart.explain().evaluate(function(explanation, error) {
      if (error || !explanation || typeof explanation.tree !== 'string') {
        print('Rule-text check unavailable for fold ' + j.fold, error || 'No supported tree text returned');
        return;
      }
      var ruleModel = ee.Classifier.decisionTree(explanation.tree);
      var check = pred.classify(ruleModel, 'rule_class').map(function(f) {
        return f.set('rule_mismatch', ee.Number(f.get('cart_class')).neq(f.get('rule_class')));
      });
      print('Rule-text mismatches, fold ' + j.fold + ' (expected 0)',
        check.filter(ee.Filter.eq('rule_mismatch', 1)).size());
    });

    // One-factor-at-a-time model sensitivities, not causal climate projections.
    var specs = [
      {name: 'baseline', dt: 0, rain: 1},
      {name: 'air_temp_plus_1C', dt: 1, rain: 1},
      {name: 'precip_plus_10pct', dt: 0, rain: 1.1}
    ];
    specs.forEach(function(s) {
      var changes = j.testing.map(function(f) {
        var adjusted = f.set({
          scenario: s.name, test_fold: j.fold,
          warm_temp_c: ee.Number(f.get('warm_temp_c')).add(s.dt),
          annual_precip_mm: ee.Number(f.get('annual_precip_mm')).multiply(s.rain)
        });
        var supported = ee.Number(1);
        PREDICTORS.forEach(function(name) {
          var v = ee.Number(adjusted.get(name));
          supported = supported.multiply(v.gte(j.training.aggregate_min(name))
            .and(v.lte(j.training.aggregate_max(name))));
        });
        return adjusted.set('within_marginal_training_ranges', supported);
      }).classify(cart, 'scenario_cart_class');
      scenarioCollections.push(changes);
    });
  });
  var predictions = ee.FeatureCollection(heldOut).flatten();
  var summary = ee.FeatureCollection(rows);
  print('All spatial-fold metrics: weak-label membership only', summary);
  print('Out-of-fold CART confusion matrix, pooled disjoint test folds',
    predictions.errorMatrix('match_y', 'cart_class', [0, 1]));
  print('Out-of-fold RF confusion matrix', predictions.errorMatrix('match_y', 'rf_class', [0, 1]));

  // Refit after the fixed evaluation, using all complete eligible rows.
  // Outputs for rows in the fitting cohort are marked in-sample.
  var finalTraining = balancedTraining(cohort);
  var finalCart = fitCart(finalTraining, PREDICTORS, MAX_LEAVES);
  var finalForest = fitForest(finalTraining);
  print('Final CART explanation', finalCart.explain());
  // Optional Tasks exports preserve trained models for subsequent reuse.
  Export.classifier.toAsset({classifier: finalCart,
    description: 'GLO2024_save_Cart_weak_v1', assetId: CART_ASSET});
  Export.classifier.toAsset({classifier: finalForest,
    description: 'GLO2024_save_RF_weak_v1', assetId: RF_ASSET});
  var fitIds = finalTraining.aggregate_array('lake_uid');
  var scoring = complete.filter(ee.Filter.eq('glac_fed', 1))
    .filter(ee.Filter.or(ee.Filter.eq('excl_15', 0), ee.Filter.eq('match_y', 1)))
    .filter(ee.Filter.eq('pos_near', 0))
    .map(function(f) {
      var supported = ee.Number(1);
      PREDICTORS.forEach(function(name) {
        var v = ee.Number(f.get(name));
        supported = supported.multiply(v.gte(finalTraining.aggregate_min(name))
          .and(v.lte(finalTraining.aggregate_max(name))));
      });
      return f.set({
        used_in_fit: ee.Number(ee.Algorithms.If(fitIds.contains(f.get('lake_uid')), 1, 0)),
        within_marginal_training_ranges: supported,
        output_meaning: 'similarity_to_retained_historical_PDGL_labels_not_GLOF_probability'
      });
    }).classify(finalCart, 'cart_screen').classify(finalForest, 'rf_screen');
  var shown = ee.Join.saveFirst('scored').apply({
    primary: raw, secondary: scoring,
    condition: ee.Filter.equals({leftField: 'lake_uid', rightField: 'lake_uid'})
  });
  var scorePolygons = ee.FeatureCollection(shown).filter(ee.Filter.notNull(['scored']))
    .map(function(f) {
      var s = ee.Feature(f.get('scored'));
      return ee.Feature(f.geometry(), s.toDictionary());
    });
  Map.addLayer(scorePolygons.filter(ee.Filter.eq('cart_screen', 1)).style({
    color: 'ff9900', fillColor: 'ff990066', width: 2
  }), {}, 'CART historical-label similarity class 1');

  Export.table.toDrive({collection: checks, description: 'GLO2024_fold_counts', fileFormat: 'CSV'});
  Export.table.toDrive({collection: summary, description: 'GLO2024_weak_label_metrics', fileFormat: 'CSV'});
  Export.table.toDrive({collection: predictions, description: 'GLO2024_out_of_fold_predictions', fileFormat: 'CSV'});
  Export.table.toDrive({collection: scoring, description: 'GLO2024_exploratory_screening', fileFormat: 'CSV'});
  Export.table.toDrive({collection: ee.FeatureCollection(scenarioCollections).flatten(),
    description: 'GLO2024_model_sensitivity', fileFormat: 'CSV'});
  print('Training and evaluation are defined. Actual results appear after GEE computes them.');
  print('Metrics are for a positive-vs-unlisted task. Specialist review and genuine negative labels remain necessary for hazard validation.');
}

if (STAGE === 'EXTRACT') {
  extractInputs();
} else if (STAGE === 'TRAIN') {
  trainAndEvaluate();
} else {
  throw new Error('STAGE must be EXTRACT or TRAIN.');
}
