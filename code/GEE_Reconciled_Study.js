// Reconciled study, 2026-11-27. Freeze this complete script with its exports.
// The validity filters MUST precede the eligible filter, matching the original.
// A paired diagnostic reproduced different training samples when reversed.
// Labels describe historical list membership, not current safety or GLOF risk.
var T = ee.FeatureCollection('projects/deft-manifest-427011-p7/assets/glo_2024_inputs_v1');
var F = ['log_area','elevation_m','surround_slope_deg','warm_temp_c',
         'annual_precip_mm','modis_lst_c','modis_snow_freq'];
var SEED=20261110, REPEATS=5;
var SAVE_CLASSIFIERS=false; // Asset reload verification failed. Do not use those assets as validated models.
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
function sample(pool) {
  return ee.FeatureCollection(['Koshi','Gandaki','Karnali'].map(function(basin) {
    var here=pool.filter(ee.Filter.eq('basin',basin));
    var p=here.filter(ee.Filter.eq('match_y',1));
    var u=here.filter(ee.Filter.eq('match_y',0))
      .randomColumn('sample_u',SEED,'uniform',['lake_uid'])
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
function shuffle(rows,name,seed) {
  var ordered=rows.sort('lake_uid').toList(rows.size());
  var values=rows.randomColumn('shuffle_u',seed,'uniform',['lake_uid']).sort('shuffle_u').aggregate_array(name);
  return ee.FeatureCollection(ordered.zip(values).map(function(pair) {
    pair=ee.List(pair);return ee.Feature(pair.get(0)).set(name,pair.get(1));
  }));
}
var metrics=[],predictions=[],manifests=[],rules=[],permutations=[],shifts=[];
function study(c,name,growth) {
  var held=[];
  [0,1,2].forEach(function(fold) {
    var test=c.filter(ee.Filter.eq('fold',fold));
    var cells=test.aggregate_array('era_cell').distinct();
    var pool=c.filter(ee.Filter.neq('fold',fold)).filter(ee.Filter.inList('era_cell',cells).not());
    var train=sample(pool);
    manifests.push(train.map(function(f) {return ee.Feature(null,f.toDictionary(F.concat([
      'lake_uid','match_y','basin','era_cell','block_id','sample_u'])))
      .set({study:name,held_out_fold:fold,role:'train'});}));
    var tree=cart(train,'match_y',F,8),forest=rf(train,F);
    var p=test.classify(tree,'cart_all')
      .classify(cart(train,'match_y',['log_area'],8),'cart_area')
      .classify(cart(train,'match_y',['log_area'],2),'cart_area_stump')
      .classify(forest,'rf_original').classify(rf(train,['log_area']),'rf_area');
    if(growth) p=p.classify(rf(train,F.concat(['growth_pct'])),'rf_growth');
    var teacher=train.classify(forest,'rf_teacher');
    var surrogate=cart(teacher,'rf_teacher',F,4);
    p=p.classify(surrogate,'rf_surrogate').map(function(f) {return f.set({study:name,all_unlisted:0});});
    var models=['cart_all','cart_area','cart_area_stump','rf_original','rf_area','all_unlisted'];
    if(growth) models.push('rf_growth');
    models.forEach(function(m) {metrics.push(score(p,'match_y',m,name,fold));});
    metrics.push(score(p,'rf_original','rf_surrogate',name,fold));
    held.push(p);
    rules.push(ee.Feature(null,{study:name,fold:fold,
      cart_rules:tree.explain().get('tree'),surrogate_rules:surrogate.explain().get('tree'),
      train_ids:train.aggregate_array('lake_uid').sort().join('|')}));
    if(name==='base') {
      if(SAVE_CLASSIFIERS) {
      Export.classifier.toAsset({classifier:forest,description:PREFIX+'_fold'+fold+'_rf',
        assetId:'projects/deft-manifest-427011-p7/assets/glo2024_reconciled_20261127_fold'+fold+'_rf'});
      Export.classifier.toAsset({classifier:surrogate,description:PREFIX+'_fold'+fold+'_surrogate',
        assetId:'projects/deft-manifest-427011-p7/assets/glo2024_reconciled_20261127_fold'+fold+'_surrogate'});
      }
      F.forEach(function(feature,j) {
        for(var k=0;k<REPEATS;k++) {
          var q=shuffle(p,feature,SEED+1000*fold+100*j+k).classify(forest,'rf_shuffled');
          permutations.push(score(q,'rf_original','rf_shuffled',name,fold)
            .set({feature:feature,repetition:k,flips:q.filter(ee.Filter.notEquals({leftField:'rf_original',rightField:'rf_shuffled'})).size()}));
        }
      });
      [['air_plus_1C',1,1],['rain_plus_10pct',0,1.1],['combined',1,1.1]].forEach(function(s) {
        var q=p.map(function(f) {return f.set({warm_temp_c:ee.Number(f.get('warm_temp_c')).add(s[1]),
          annual_precip_mm:ee.Number(f.get('annual_precip_mm')).multiply(s[2])});})
          .classify(forest,'rf_shifted').classify(surrogate,'surrogate_shifted');
        shifts.push(score(q,'rf_shifted','surrogate_shifted',s[0],fold)
          .set({flips:q.filter(ee.Filter.notEquals({leftField:'rf_original',rightField:'rf_shifted'})).size()}));
      });
      // Exact exported CART rule replay is a separate representation check.
      var replay=ee.Classifier.decisionTree(ee.String(tree.explain().get('tree')));
      var check=p.classify(replay,'cart_replay');
      metrics.push(ee.Feature(null,{study:name,fold:fold,target:'cart_all',prediction:'cart_replay',
        n:p.size(),mismatches:check.filter(ee.Filter.notEquals({leftField:'cart_all',rightField:'cart_replay'})).size()}));
    }
  });
  var pooled=ee.FeatureCollection(held).flatten();
  var models=['cart_all','cart_area','cart_area_stump','rf_original','rf_area','all_unlisted'];
  if(growth) models.push('rf_growth');
  models.forEach(function(m) {metrics.push(score(pooled,'match_y',m,name,'pooled'));});
  metrics.push(score(pooled,'rf_original','rf_surrogate',name,'pooled'));
  predictions.push(pooled);
  print(name+' count and matches',c.size(),c.filter(ee.Filter.eq('match_y',1)).size());
  print(name+' RF pooled matrix',pooled.errorMatrix('match_y','rf_original',[0,1]));
  print(name+' surrogate pooled matrix',pooled.errorMatrix('rf_original','rf_surrogate',[0,1]));
}
study(cohort,'base',false);
var paired=cohort.filter(ee.Filter.notNull(['area2017'])).filter(ee.Filter.gt('area2017',0))
  .map(function(f) {return f.set('growth_pct',ee.Number(f.get('area_km2')).divide(f.get('area2017')).subtract(1).multiply(100));});
study(paired,'growth',true);
study(cohort.filter(ee.Filter.gte('area_km2',0.02)),'size_002',false);
// Explicit selectors preserve fields absent from the first feature (e.g. growth).
Export.table.toDrive({collection:ee.FeatureCollection(metrics),description:PREFIX+'_metrics_complete',fileFormat:'CSV',
  selectors:['study','fold','target','prediction','tn','fp','fn','tp','target_0','target_1','agreement',
    'agreement_on_target_0','agreement_on_target_1','balanced_agreement','precision','n','mismatches']});
Export.table.toDrive({collection:ee.FeatureCollection(predictions).flatten(),description:PREFIX+'_predictions_complete',fileFormat:'CSV',
  selectors:['study','fold','lake_uid','match_y','basin','block_id','era_cell','prior_id','latitude','longitude',
    'area_km2','area2017','growth_pct','log_area','elevation_m','surround_slope_deg','warm_temp_c',
    'annual_precip_mm','modis_lst_c','modis_snow_freq','cart_all','cart_area','cart_area_stump',
    'rf_original','rf_area','rf_growth','rf_surrogate','all_unlisted']});
Export.table.toDrive({collection:ee.FeatureCollection(manifests).flatten(),description:PREFIX+'_training',fileFormat:'CSV'});
Export.table.toDrive({collection:ee.FeatureCollection(rules),description:PREFIX+'_rules',fileFormat:'CSV'});
Export.table.toDrive({collection:ee.FeatureCollection(permutations),description:PREFIX+'_permutation',fileFormat:'CSV'});
Export.table.toDrive({collection:ee.FeatureCollection(shifts),description:PREFIX+'_shifts',fileFormat:'CSV'});
