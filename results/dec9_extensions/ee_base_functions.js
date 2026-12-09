// Function excerpt observed in code/GEE_Reconciled_Study.js and checked against
// https://code.earthengine.google.com/93e1aefdfb588195f2da4eb62df350af
// Only the shared base functions are retained. No classifier-asset export code.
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
