// Regression fixtures come from preserved CSVs, never from a new model run.
var fs=require('fs'),assert=require('assert'),vm=require('vm'),path=require('path');
var validate=require('./validate_records');
var root=__dirname,fixture=JSON.parse(fs.readFileSync(process.argv[2] || path.join(root,'fixtures/archived_record_fixture.json'),'utf8'));
var reference=JSON.parse(fs.readFileSync(path.join(root,'reference.json'),'utf8'));
var total=0;
function clone(x) {return JSON.parse(JSON.stringify(x));}
function test(name,fn) {fn();total++;console.log('PASS '+name);}
test('archived complete records reproduce all required counts',function() {
  var r=validate(clone(fixture),reference,20261110);
  assert(r.passed,JSON.stringify(r.errors));
  assert.deepStrictEqual(r.summary.forest_confusion,[[814,45],[15,17]]);
  assert.deepStrictEqual(r.summary.surrogate_confusion,[[811,18],[14,48]]);
});
test('record order cannot create false mismatches',function() {
  var f=clone(fixture);f.folds.reverse();
  f.folds.forEach(function(x) {x.predictions.reverse();x.training.reverse();});
  assert(validate(f,reference,20261110).passed);
});
test('a single changed forest decision fails the gate',function() {
  var f=clone(fixture);f.folds[0].predictions[0].rf_original^=1;
  assert(!validate(f,reference,20261110).passed);
});
test('one missing lake fails even when all remaining predictions agree',function() {
  var f=clone(fixture);f.folds[0].predictions.pop();
  assert(!validate(f,reference,20261110).passed);
});
test('a duplicate lake cannot replace a missing lake',function() {
  var f=clone(fixture);f.folds[0].predictions[1]=clone(f.folds[0].predictions[0]);
  assert(!validate(f,reference,20261110).passed);
});
test('changed measurements fail independently of prediction agreement',function() {
  var f=clone(fixture);f.folds[0].predictions[0].log_area+=0.1;
  assert(!validate(f,reference,20261110).passed);
});
test('training/test climate-cell overlap is rejected',function() {
  var f=clone(fixture);f.folds[0].training[0].era_cell=f.folds[0].predictions[0].era_cell;
  assert(!validate(f,reference,20261110).passed);
});
test('changed training identities fail',function() {
  var f=clone(fixture);f.folds[0].training[0].lake_uid='UNEXPECTED';
  assert(!validate(f,reference,20261110).passed);
});
test('malformed snapshot fails closed',function() {
  assert(!validate({},reference,20261110).passed);
});
test('incomplete or duplicate folds fail',function() {
  var f=clone(fixture);f.folds[2]=clone(f.folds[1]);
  assert(!validate(f,reference,20261110).passed);
});
function simulate(corruptBase,corruptVariant,enableVariants) {
  var calls=[],exports=[];
  var source=fs.readFileSync(path.join(root,'run_seed_variability.js'),'utf8');
  source=source.slice(source.indexOf('function evaluateRun('));
  var context={REFERENCE:reference,CREATE_VARIANTS:enableVariants,
    SAMPLING_SEEDS:Array.from({length:20},function(_,i) {return 20261201+i;}),
    validateRecords:validate,print:function(){},
    exportValidated:function(r,s) {exports.push(s);},
    runSnapshot:function(seed) {
      calls.push(seed);var snap=clone(fixture);
      if((seed===20261110 && corruptBase) || (seed===20261201 && corruptVariant))
        snap.folds[0].predictions.pop();
      return {evaluate:function(callback) {callback(snap,null);}};
    }};
  vm.runInNewContext(source,context);
  return {calls:calls,exports:exports};
}
test('failed base creates zero variants and zero exports',function() {
  var r=simulate(true,false,true);
  assert.deepStrictEqual(r.calls,[20261110]);assert.deepStrictEqual(r.exports,[]);
});
test('gate-only mode evaluates and exports the base only',function() {
  var r=simulate(false,false,false);
  assert.deepStrictEqual(r.calls,[20261110]);assert.deepStrictEqual(r.exports,[20261110]);
});
test('successful gating follows exactly the 20 registered seeds',function() {
  var r=simulate(false,false,true);
  assert.deepStrictEqual(r.calls,[20261110].concat(Array.from({length:20},function(_,i) {return 20261201+i;})));
  assert.deepStrictEqual(r.exports,r.calls);
});
test('invalid variant stops subsequent execution and export',function() {
  var r=simulate(false,true,true);
  assert.deepStrictEqual(r.calls,[20261110,20261201]);assert.deepStrictEqual(r.exports,[20261110]);
});
test('export uses the exact validated records',function() {
  var source=fs.readFileSync(path.join(root,'run_seed_variability.js'),'utf8');
  source=source.slice(source.indexOf('function exportValidated('),source.indexOf('function evaluateRun('));
  var actual;
  var context={FOLDER:'test',SELECTORS:[],ee:{Feature:function(g,p) {return p;},FeatureCollection:function(x) {return x;}},
    Export:{table:{toDrive:function(p) {actual=p;}}}};
  vm.runInNewContext(source,context);
  var result=validate(clone(fixture),reference,20261110);
  context.exportValidated(result,20261110,'base');
  var exported=JSON.parse(JSON.stringify(actual.collection));
  assert.strictEqual(exported.length,891+208+3);
  assert.deepStrictEqual(exported.filter(function(x) {return x.record_type==='prediction';}).map(function(x) {return x.lake_uid;}),
    result.predictions.map(function(x) {return x.lake_uid;}));
  assert(exported.every(function(x) {return x.sampling_seed===20261110 && x.forest_seed===20261110;}));
});
console.log(JSON.stringify({passed:total,fixture:'archived records; not a cloud rerun'}));
