// Validate complete records from one evaluated snapshot. No positional joins.
function validateRecords(snapshot, reference, samplingSeed) {
  var errors=[], predictions=[], training=[], rules=[], seenFolds={};
  var isBase=samplingSeed===20261110;
  var counts=[[293,11,68],[304,11,68],[294,10,72]];
  var keys=['log_area','elevation_m','surround_slope_deg','warm_temp_c',
    'annual_precip_mm','modis_lst_c','modis_snow_freq'];
  function fail(message) {errors.push(message);}
  function integer(v) {return typeof v==='number' && isFinite(v) && Math.floor(v)===v;}
  function sameSet(a,b) {return JSON.stringify(a.slice().sort())===JSON.stringify(b.slice().sort());}
  function unique(rows,key,label) {
    var seen={};
    rows.forEach(function(row) {
      var value=row[key];
      if(typeof value!=='string' || !value || seen[value]) fail(label+': missing/duplicate '+key+' '+value);
      seen[value]=true;
    });
  }
  function compareInput(row,label) {
    var original=reference.cohort[row.lake_uid];
    if(!original) {fail(label+': unexpected lake '+row.lake_uid);return;}
    ['match_y','basin','era_cell','block_id'].forEach(function(k) {
      if(row[k]!==original[k]) fail(label+': '+k+' differs for '+row.lake_uid);
    });
    keys.forEach(function(k) {
      var a=row[k],b=original[k];
      if(typeof a!=='number' || !isFinite(a) || Math.abs(a-b)>1e-12*Math.max(1,Math.abs(a),Math.abs(b)))
        fail(label+': '+k+' differs for '+row.lake_uid);
    });
  }
  function overlap(a,b,key,label) {
    var seen={};a.forEach(function(x) {seen[x[key]]=true;});
    if(b.some(function(x) {return !!seen[x[key]];})) fail(label+': train/test '+key+' overlap');
  }
  function matrix(rows,target,prediction) {
    var c=[[0,0],[0,0]];
    rows.forEach(function(row) {
      var a=row[target],b=row[prediction];
      if((a!==0 && a!==1) || (b!==0 && b!==1)) {fail('nonbinary '+target+'/'+prediction+' for '+row.lake_uid);return;}
      c[a][b]++;
    });
    return c;
  }
  if(!snapshot || !Array.isArray(snapshot.folds))
    return {passed:false,errors:['missing fold records']};
  if(snapshot.folds.length!==3) fail('expected exactly three folds');
  snapshot.folds.forEach(function(part) {
    var fold=part.fold;
    if(!integer(fold) || fold<0 || fold>2 || seenFolds[fold]) {fail('invalid/duplicate fold '+fold);return;}
    seenFolds[fold]=true;
    if(!Array.isArray(part.predictions) || !Array.isArray(part.training) || !part.rules) {fail('incomplete fold '+fold);return;}
    var p=part.predictions,t=part.training,expected=counts[fold];
    if(p.length!==expected[0]) fail('fold '+fold+': held-out count '+p.length+' != '+expected[0]);
    if(p.reduce(function(s,x) {return s+(x.match_y===1 ? 1:0);},0)!==expected[1]) fail('fold '+fold+': listed count differs');
    if(t.length!==expected[2]) fail('fold '+fold+': training count differs');
    unique(p,'lake_uid','fold '+fold+' predictions');
    unique(t,'lake_uid','fold '+fold+' training');
    p.forEach(function(row) {
      compareInput(row,'prediction');
      if(row.fold!==fold || (reference.cohort[row.lake_uid] && reference.cohort[row.lake_uid].fold!==fold))
        fail('held-out fold differs for '+row.lake_uid);
      ['rf_original','rf_surrogate','cart_all','cart_area','cart_area_stump','rf_area'].forEach(function(k) {
        if(row[k]!==0 && row[k]!==1) fail('missing/nonbinary '+k+' for '+row.lake_uid);
      });
    });
    t.forEach(function(row) {
      compareInput(row,'training');
      if(row.held_out_fold!==fold) fail('training held-out fold differs');
      if(reference.cohort[row.lake_uid] && reference.cohort[row.lake_uid].fold===fold)
        fail('training lake belongs to held-out fold');
    });
    ['lake_uid','era_cell','block_id'].forEach(function(k) {overlap(p,t,k,'fold '+fold);});
    var ids=t.map(function(x) {return x.lake_uid;});
    var positiveIds=t.filter(function(x) {return x.match_y===1;}).map(function(x) {return x.lake_uid;});
    if(!sameSet(positiveIds,reference.listed_training_ids[fold])) fail('fold '+fold+': listed training identities differ');
    if(isBase && !sameSet(ids,reference.training_ids[fold])) fail('fold '+fold+': base training identities differ');
    ['Koshi','Gandaki','Karnali'].forEach(function(basin) {
      var n=t.filter(function(x) {return x.basin===basin;}).length;
      if(n!==reference.training_basin_n[fold][basin]) fail('fold '+fold+': basin training count differs for '+basin);
    });
    if(part.rules.fold!==fold || typeof part.rules.cart_rules!=='string' || !part.rules.cart_rules ||
       typeof part.rules.surrogate_rules!=='string' || !part.rules.surrogate_rules) fail('fold '+fold+': missing rule text');
    // Derive the manifest from the evaluated training records themselves.
    rules.push({fold:fold,cart_rules:part.rules.cart_rules,surrogate_rules:part.rules.surrogate_rules,
      train_ids:ids.slice().sort().join('|')});
    predictions=predictions.concat(p);training=training.concat(t);
  });
  unique(predictions,'lake_uid','pooled predictions');
  var actualIds=predictions.map(function(x) {return x.lake_uid;});
  var missing=Object.keys(reference.cohort).filter(function(uid) {return actualIds.indexOf(uid)<0;});
  if(missing.length) fail('missing '+missing.length+' archived lakes');
  if(predictions.length!==891) fail('expected 891 complete prediction records');
  var fc=matrix(predictions,'match_y','rf_original');
  var sc=matrix(predictions,'rf_original','rf_surrogate');
  var mismatches=predictions.filter(function(x) {
    return !reference.cohort[x.lake_uid] || x.rf_original!==reference.cohort[x.lake_uid].rf_original;
  }).map(function(x) {return x.lake_uid;});
  if(isBase) {
    if(mismatches.length) fail('base forest decisions differ for '+mismatches.length+' lakes');
    if(fc[1][1]!==17 || fc[0][1]+fc[1][1]!==62) fail('base forest confusion counts differ');
    if(sc[1][1]!==48 || sc[1][0]!==14 || sc[0][1]!==18) fail('base surrogate confusion counts differ');
  }
  var summary={passed:errors.length===0,sampling_seed:samplingSeed,n:predictions.length,
    listed:fc[1][0]+fc[1][1],listed_found:fc[1][1],forest_flags:fc[0][1]+fc[1][1],
    flags_reproduced:sc[1][1],flags_missed:sc[1][0],flags_extra:sc[0][1],
    forest_confusion:fc,surrogate_confusion:sc,
    forest_prediction_mismatches_vs_base:mismatches.length,missing_ids:missing,
    mismatch_ids_vs_base:mismatches,errors:errors,
    fold_n:[0,1,2].map(function(f) {return predictions.filter(function(x) {return x.fold===f;}).length;}),
    fold_listed:[0,1,2].map(function(f) {return predictions.filter(function(x) {return x.fold===f && x.match_y===1;}).length;})};
  return {passed:summary.passed,summary:summary,errors:errors,predictions:predictions,training:training,rules:rules};
}
if(typeof module!=='undefined') module.exports=validateRecords;
