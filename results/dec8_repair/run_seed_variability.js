// Canonical model construction is injected by build_repaired_script.py.
// Only validation, transport and output handling change.
var CREATE_VARIANTS=true;
var SAMPLING_SEEDS=[20261201,20261202,20261203,20261204,20261205,
  20261206,20261207,20261208,20261209,20261210,20261211,20261212,
  20261213,20261214,20261215,20261216,20261217,20261218,20261219,20261220];
var FOLDER='dec8_repaired_sampling';
var SELECTORS=['record_type','sampling_seed','forest_seed','run_label','study',
  'fold','held_out_fold','role','lake_uid','match_y','basin','block_id','era_cell',
  'latitude','longitude','area_km2','log_area','elevation_m','surround_slope_deg',
  'warm_temp_c','annual_precip_mm','modis_lst_c','modis_snow_freq','sample_u',
  'cart_all','cart_area','cart_area_stump','rf_original','rf_area','rf_surrogate',
  'cart_rules','surrogate_rules','train_ids'];
var PREDICTION_KEYS=F.concat(['fold','lake_uid','match_y','basin','block_id','era_cell',
  'latitude','longitude','area_km2','cart_all','cart_area','cart_area_stump',
  'rf_original','rf_area','rf_surrogate']);
var TRAINING_KEYS=F.concat(['lake_uid','match_y','basin','era_cell','block_id','sample_u','held_out_fold']);
function records(collection,keys) {
  // A fixed bound larger than the complete study avoids relying on a separate
  // size aggregation to choose how many records are transferred.
  return collection.toList(10000).map(function(x) {return ee.Feature(x).toDictionary(keys);});
}
function runSnapshot(samplingSeed) {
  var folds=[];
  [0,1,2].forEach(function(fold) {
    var test=cohort.filter(ee.Filter.eq('fold',fold));
    var cells=test.aggregate_array('era_cell').distinct();
    var pool=cohort.filter(ee.Filter.neq('fold',fold))
      .filter(ee.Filter.inList('era_cell',cells).not());
    var train=sample(pool,samplingSeed);
    var tree=cart(train,'match_y',F,8),forest=rf(train,F);
    var p=test.classify(tree,'cart_all')
      .classify(cart(train,'match_y',['log_area'],8),'cart_area')
      .classify(cart(train,'match_y',['log_area'],2),'cart_area_stump')
      .classify(forest,'rf_original').classify(rf(train,['log_area']),'rf_area');
    var teacher=train.classify(forest,'rf_teacher');
    var surrogate=cart(teacher,'rf_teacher',F,4);
    p=p.classify(surrogate,'rf_surrogate');
    var manifest=train.map(function(f) {return ee.Feature(null,f.toDictionary(
      F.concat(['lake_uid','match_y','basin','era_cell','block_id','sample_u'])))
      .set({held_out_fold:fold});});
    folds.push(ee.Dictionary({fold:fold,predictions:records(p,PREDICTION_KEYS),
      training:records(manifest,TRAINING_KEYS),rules:ee.Dictionary({fold:fold,
        cart_rules:tree.explain().get('tree'),surrogate_rules:surrogate.explain().get('tree')})}));
  });
  return ee.Dictionary({folds:ee.List(folds)});
}
function exportValidated(result,seed,label) {
  var features=[];
  function add(rows,type) {
    rows.forEach(function(row) {
      var properties={};Object.keys(row).forEach(function(k) {properties[k]=row[k];});
      properties.record_type=type;properties.sampling_seed=seed;
      properties.forest_seed=20261110;properties.run_label=label;properties.study='base';
      if(type==='training') properties.role='train';
      features.push(ee.Feature(null,properties));
    });
  }
  add(result.predictions,'prediction');add(result.training,'training');add(result.rules,'rules');
  // Export the exact validated records, without evaluating the fitted models again.
  Export.table.toDrive({collection:ee.FeatureCollection(features),folder:FOLDER,
    description:'dec9_sampling_'+label+'_'+seed,fileNamePrefix:'dec9_sampling_'+label+'_'+seed,
    fileFormat:'CSV',selectors:SELECTORS});
}
function evaluateRun(seed,label,onPass) {
  print('Evaluating '+label+' '+seed+' as complete records.');
  runSnapshot(seed).evaluate(function(snapshot,error) {
    if(error) {print('STOP: Earth Engine execution error',error);return;}
    var result;
    try {result=validateRecords(snapshot,REFERENCE,seed);}
    catch(e) {print('STOP: malformed Earth Engine snapshot',String(e));return;}
    print(label==='base' ? 'REPRODUCTION_GATE_JSON':'RUN_VALIDATION_JSON',JSON.stringify(result.summary || result));
    if(!result.passed) {print('STOP: record validation failed. No further runs or exports created.',result.errors);return;}
    exportValidated(result,seed,label);
    onPass();
  });
}
function nextVariant(index) {
  if(index===SAMPLING_SEEDS.length) {
    print('DONE: 21 validated CSV export tasks created. Start these tasks in Tasks.');return;
  }
  evaluateRun(SAMPLING_SEEDS[index],'variant',function() {nextVariant(index+1);});
}
print('Base reproduction gate first. Thresholds and forest seed are unchanged.');
evaluateRun(20261110,'base',function() {
  print('GATE PASS: all 891 forest decisions, frozen inputs and base training IDs match.');
  if(CREATE_VARIANTS) nextVariant(0);
  else print('Gate-only mode: validated base export created; variants disabled.');
});
