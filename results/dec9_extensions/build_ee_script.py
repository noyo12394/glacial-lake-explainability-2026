#!/usr/bin/env python3
"""Derive a new Code Editor script without editing the canonical source."""
import csv
import argparse
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
SOURCE = OUT/'ee_base_functions.js'
parser = argparse.ArgumentParser()
parser.add_argument('--template-only', action='store_true', help='Write a guarded template without reading unavailable archive files')
parser.add_argument('--archive', type=Path, default=ROOT/'data/archive/GLO2024_out_of_fold_predictions.csv')
parser.add_argument('--training', type=Path, default=ROOT/'data/reconciled/GLO2024_reconciled_20261127_training.csv')
args = parser.parse_args()
source = SOURCE.read_text()
start = source.index('var T =')
end = len(source)
functions = source[start:end]
assert functions.count('function sample(pool)') == 1
assert functions.count(".randomColumn('sample_u',SEED,'uniform',['lake_uid'])") == 1
functions = functions.replace('function sample(pool)', 'function sample(pool,samplingSeed)')
functions = functions.replace(".randomColumn('sample_u',SEED,'uniform',['lake_uid'])",
                              ".randomColumn('sample_u',samplingSeed,'uniform',['lake_uid'])")
def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))
if args.template_only:
    expected, train_ids = None, None
else:
    validation = json.loads((OUT/'task_a_validation.json').read_text())['sources']
    for path,key in [(args.archive,'archive'),(args.training,'training')]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==validation[key]['sha256'], 'STOP: reference SHA256 differs from Task A: '+str(path)
    archive = read(args.archive)
    training = [x for x in read(args.training) if x['study'] == 'base']
    expected = {x['lake_uid']: int(x['rf_class']) for x in archive}
    assert len(expected) == 891 and sum(expected.values()) == 62
    train_ids = ['|'.join(sorted(x['lake_uid'] for x in training if int(x['held_out_fold']) == f)) for f in range(3)]
header = '// December 9 extensions; pre-registered December 3, 2026.\n'
header += '// Run in a NEW script named dec9_seed_variability. Never load classifier assets.\n'
header += '// Variants and exports are created ONLY after the original-sample gate passes.\n'
header += '// Observed original-function excerpt SHA256: ' + hashlib.sha256(source.encode()).hexdigest() + '\n'
header += 'var EXPECTED_RF = ' + json.dumps(expected, separators=(',', ':')) + ';\n'
header += 'var EXPECTED_TRAIN_IDS = ' + json.dumps(train_ids) + ';\n'
header += 'var SAMPLING_SEEDS = ' + json.dumps(list(range(20261201, 20261221))) + ';\n'
header += "if (EXPECTED_RF === null || EXPECTED_TRAIN_IDS === null) { throw new Error('STOP: archived reference files unavailable. Run build_ee_script.py with readable, SHA256-matching archive and training CSVs to create dec9_seed_variability.js. Do not run this template.'); }\n"
body = r'''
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
'''
target = OUT/('dec9_seed_variability.template.js' if args.template_only else 'dec9_seed_variability.js')
with target.open('x') as f:
    f.write(header + functions + body)
print(target)
