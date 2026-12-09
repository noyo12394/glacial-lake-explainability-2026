// December 9 extensions; pre-registered December 3, 2026.
// Run in a NEW script named dec9_seed_variability. Never load classifier assets.
// Variants and exports are created ONLY after the original-sample gate passes.
// Observed original-function excerpt SHA256: 6d12fb5a8b98e186deb6f25a00a9b0738d5fea4ec99d332a3d8ff1a5cce85028
var EXPECTED_RF = null;
var EXPECTED_TRAIN_IDS = null;
var SAMPLING_SEEDS = [20261201, 20261202, 20261203, 20261204, 20261205, 20261206, 20261207, 20261208, 20261209, 20261210, 20261211, 20261212, 20261213, 20261214, 20261215, 20261216, 20261217, 20261218, 20261219, 20261220];
if (EXPECTED_RF === null || EXPECTED_TRAIN_IDS === null) { throw new Error('STOP: archived reference files unavailable. Run build_ee_script.py with readable, SHA256-matching archive and training CSVs to create dec9_seed_variability.js. Do not run this template.'); }
var T = ee.FeatureCollection('projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1');
var F = ['log_area','elevation_m','surround_slope_deg','warm_temp_c',
         'annual_precip_mm','modis_lst_c','modis_snow_freq'];
var SEED=20261110, REPEATS=5;
var PREFIX='GLO2024_reconciled_20261127';
function valid(t) {
  return t.filter(ee.Filter.notNull(F.concat(['era_cell'])))
    .filter(ee.Filter.gt('area_km2',0)).filter(ee.Filter.gte('surround_slope_deg',0))
    .filter(ee.Filter.lte('surround_slope_deg',90))
    .filter(ee.Filter.gte('annual_precip_mm',0))
    .filter(ee.Filter.gte('modis_snow_freq',0)).filter(ee.Filter.lte('modis_snow_freq',1));
}
var complete=valid(T);
var cohort=complete.filter(ee.Filter.eq('eligible',1));
function sample(pool,samplingSeed) {
  return ee.FeatureCollection(['Koshi','Gandaki','Karnali'].map(function(basin) {
    var here=pool.filter(ee.Filter.eq('basin',basin));
    var p=here.filter(ee.Filter.eq('match_y',1));
    var u=here.filter(ee.Filter.eq('match_y',0))
      .randomColumn('sample_u',samplingSeed,'uniform',['lake_uid'])
      .sort('sample_u').limit(p.size().multiply(3));
    return p.merge(u);
  })).flatten();
}
function cart(t,label,f,leaves) {
  return ee.Classifier.smileCart(leaves,3).train({features:t,classProperty:label,inputProperties:f});
}
function rf(t,f) {
  return ee.Classifier.smileRandomForest({numberOfTrees:100,minLeafPopulation:3,maxNodes:32,seed:SEED})
    .train({features:t,classProperty:'match_y',inputProperties:f});
}
function score(p,target,pred,study,fold) {
  var a=p.errorMatrix(target,pred,[0,1]).array();
  var tn=ee.Number(a.get([0,0])),fp=ee.Number(a.get([0,1]));
  var fn=ee.Number(a.get([1,0])),tp=ee.Number(a.get([1,1]));
  var n0=tn.add(fp),n1=tp.add(fn);
  var pos=tp.divide(n1.max(1)),neg=tn.divide(n0.max(1));
  return ee.Feature(null,{study:study,fold:fold,target:target,prediction:pred,
    tn:tn,fp:fp,fn:fn,tp:tp,target_0:n0,target_1:n1,
    agreement:tp.add(tn).divide(n0.add(n1).max(1)),
    agreement_on_target_1:ee.Algorithms.If(n1.gt(0),pos,null),
    agreement_on_target_0:ee.Algorithms.If(n0.gt(0),neg,null),
    balanced_agreement:ee.Algorithms.If(n0.gt(0).and(n1.gt(0)),pos.add(neg).divide(2),null),
    precision:ee.Algorithms.If(tp.add(fp).gt(0),tp.divide(tp.add(fp).max(1)),null)});
}

var FOLDER = 'dec9_extensions';
var RUN_PREFIX = 'dec9_sampling';
var SELECTORS = ['record_type','sampling_seed','forest_seed','run_label','study',
  'fold','held_out_fold','role','lake_uid','match_y','basin','block_id','era_cell',
  'latitude','longitude','area_km2','log_area','elevation_m','surround_slope_deg',
  'warm_temp_c','annual_precip_mm','modis_lst_c','modis_snow_freq','sample_u',
  'cart_all','cart_area','cart_area_stump','rf_original','rf_area','rf_surrogate',
  'cart_rules','surrogate_rules','train_ids','target','prediction','tn','fp','fn',
  'tp','target_0','target_1','agreement','agreement_on_target_0',
  'agreement_on_target_1','balanced_agreement','precision'];

function run(samplingSeed,runLabel) {
  var held=[],manifests=[],rules=[],metrics=[];
  [0,1,2].forEach(function(fold) {
    var test=cohort.filter(ee.Filter.eq('fold',fold));
    var cells=test.aggregate_array('era_cell').distinct();
    var pool=cohort.filter(ee.Filter.neq('fold',fold))
      .filter(ee.Filter.inList('era_cell',cells).not());
    var train=sample(pool,samplingSeed);
    manifests.push(train.map(function(f) {
      return ee.Feature(null,f.toDictionary(F.concat([
        'lake_uid','match_y','basin','era_cell','block_id','sample_u'])))
        .set({study:'base',held_out_fold:fold,role:'train',record_type:'training'});
    }));
    var tree=cart(train,'match_y',F,8),forest=rf(train,F);
    var p=test.classify(tree,'cart_all')
      .classify(cart(train,'match_y',['log_area'],8),'cart_area')
      .classify(cart(train,'match_y',['log_area'],2),'cart_area_stump')
      .classify(forest,'rf_original').classify(rf(train,['log_area']),'rf_area');
    var teacher=train.classify(forest,'rf_teacher');
    var surrogate=cart(teacher,'rf_teacher',F,4);
    p=p.classify(surrogate,'rf_surrogate').map(function(f) {
      return f.set({study:'base',record_type:'prediction'});
    });
    held.push(p);
    rules.push(ee.Feature(null,{study:'base',fold:fold,record_type:'rules',
      cart_rules:tree.explain().get('tree'),
      surrogate_rules:surrogate.explain().get('tree'),
      train_ids:train.aggregate_array('lake_uid').sort().join('|')}));
    ['cart_all','cart_area','cart_area_stump','rf_original','rf_area'].forEach(function(m) {
      metrics.push(score(p,'match_y',m,'base',fold).set('record_type','metric'));
    });
    metrics.push(score(p,'rf_original','rf_surrogate','base',fold).set('record_type','metric'));
  });
  var predictions=ee.FeatureCollection(held).flatten();
  ['cart_all','cart_area','cart_area_stump','rf_original','rf_area'].forEach(function(m) {
    metrics.push(score(predictions,'match_y',m,'base','pooled').set('record_type','metric'));
  });
  metrics.push(score(predictions,'rf_original','rf_surrogate','base','pooled')
    .set('record_type','metric'));
  var training=ee.FeatureCollection(manifests).flatten();
  var ruleRows=ee.FeatureCollection(rules);
  var all=predictions.merge(training).merge(ruleRows).merge(ee.FeatureCollection(metrics))
    .map(function(f) {return f.set({sampling_seed:samplingSeed,forest_seed:20261110,run_label:runLabel});});
  return {predictions:predictions,training:training,rules:ruleRows,all:all};
}

function exportRun(result,seed,label) {
  Export.table.toDrive({collection:result.all,folder:FOLDER,
    description:RUN_PREFIX+'_'+label+'_'+seed,
    fileNamePrefix:RUN_PREFIX+'_'+label+'_'+seed,fileFormat:'CSV',selectors:SELECTORS});
}

// ONLY this original-sample fit is evaluated before the gate.
var base=run(20261110,'base');
var ordered=base.predictions.sort('lake_uid');
var gate=ee.Dictionary({
  ids:ordered.aggregate_array('lake_uid'),
  rf:ordered.aggregate_array('rf_original'),
  forest_confusion:ordered.errorMatrix('match_y','rf_original',[0,1]).array(),
  surrogate_confusion:ordered.errorMatrix('rf_original','rf_surrogate',[0,1]).array(),
  train_ids:base.rules.sort('fold').aggregate_array('train_ids'),
  n:ordered.size(),listed:ordered.filter(ee.Filter.eq('match_y',1)).size(),
  fold_n:ee.List([0,1,2]).map(function(f) {return ordered.filter(ee.Filter.eq('fold',f)).size();}),
  fold_listed:ee.List([0,1,2]).map(function(f) {
    return ordered.filter(ee.Filter.eq('fold',f)).filter(ee.Filter.eq('match_y',1)).size();
  })
});
print('Reproduction gate running. No variants have been created.');
gate.evaluate(function(v,error) {
  if(error) {print('STOP: Earth Engine gate execution error',error);return;}
  var mismatches=[],seen={};
  v.ids.forEach(function(uid,i) {
    if(!Object.prototype.hasOwnProperty.call(EXPECTED_RF,uid) ||
       v.rf[i]!==EXPECTED_RF[uid] || seen[uid]) mismatches.push(uid);
    seen[uid]=true;
  });
  Object.keys(EXPECTED_RF).forEach(function(uid) {if(!seen[uid]) mismatches.push(uid);});
  var fc=v.forest_confusion,sc=v.surrogate_confusion;
  var summary={n:v.n,listed:v.listed,listed_found:fc[1][1],
    forest_flags:fc[0][1]+fc[1][1],flags_reproduced:sc[1][1],
    flags_missed:sc[1][0],flags_extra:sc[0][1],
    prediction_mismatches:mismatches.length,
    training_ids_equal:JSON.stringify(v.train_ids)===JSON.stringify(EXPECTED_TRAIN_IDS),
    fold_n:v.fold_n,fold_listed:v.fold_listed};
  var pass=v.n===891 && v.listed===32 && fc[1][1]===17 &&
    fc[0][1]+fc[1][1]===62 && sc[1][1]===48 && sc[1][0]===14 && sc[0][1]===18 &&
    mismatches.length===0 && summary.training_ids_equal &&
    JSON.stringify(v.fold_n)==='[293,304,294]' && JSON.stringify(v.fold_listed)==='[11,11,10]';
  summary.passed=pass;
  print('REPRODUCTION_GATE_JSON',JSON.stringify(summary));
  if(!pass) {print('STOP: reproduction gate failed. No variants or exports created.');return;}
  print('GATE PASS: all 891 predictions and original training identities reproduced.');
  exportRun(base,20261110,'base');
  SAMPLING_SEEDS.forEach(function(seed) {exportRun(run(seed,'variant'),seed,'variant');});
  print('Created 21 CSV export tasks in the Tasks tab (base + 20 variants).');
  print('Start those tasks and download the CSVs from Drive folder '+FOLDER+'.');
});
