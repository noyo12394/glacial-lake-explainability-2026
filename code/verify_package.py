"""Independent checks of scientific records and delivered artifacts."""
from pathlib import Path
import json
import re
import hashlib
import joblib
import numpy as np
import pandas as pd
from pypdf import PdfReader

R=Path(__file__).resolve().parents[1]
D=R/'data/reconciled'
prefix='GLO2024_reconciled_20261127_'
p=pd.read_csv(D/(prefix+'predictions_complete.csv'))
t=pd.read_csv(D/(prefix+'training.csv'))
m=pd.read_csv(R/'results/gee/pooled_metrics.csv')
rules=pd.read_csv(D/(prefix+'rules.csv'))
diag=pd.read_csv(D/'GLO2024_filter_order_diagnostic_20261127.csv')
base=p.loc[p.study=='base']
checks={}
for study,n in [('base',891),('growth',875),('size_002',705)]:
    cohort=p.loc[p.study==study]
    assert len(cohort)==cohort.lake_uid.nunique()==n
    assert int(cohort.match_y.sum())==32
    for fold in [0,1,2]:
        train=t.loc[(t.study==study)&(t.held_out_fold==fold)]
        test=cohort.loc[cohort.fold==fold]
        for key in ['lake_uid','era_cell','block_id']:
            assert not set(train[key])&set(test[key])
        if study=='base':
            original=diag.loc[(diag.fold==fold)&(diag.variant=='original_filter_order')].iloc[0]
            assert set(train.lake_uid)==set(original.train_ids.split('|'))
checks['cohort_counts_and_training_separation']=True
checks['reconciled_training_ids_match_original_path']=True

def parse_tree(text):
    result={}
    for line in text.replace('\\n','\n').splitlines():
        match=re.match(r'^\s*(\d+)\)\s+(\S+)\s+(\d+)\s+(\S+)\s+([01])\s+\(',line)
        if match:
            node,condition,n,loss,cls=match.groups()
            result[int(node)]=dict(condition=condition,cls=int(cls),leaf=line.rstrip().endswith('*'))
    assert 1 in result
    return result

def predict_tree(nodes,row):
    node=1
    while not nodes[node]['leaf']:
        left=2*node
        condition=nodes[left]['condition']
        match=re.match(r'([A-Za-z_][A-Za-z_0-9]*)(<=|>)([-+0-9.eE]+)',condition)
        assert match,condition
        feature,op,value=match.groups()
        assert op=='<='
        node=left if row[feature]<=float(value) else left+1
    return nodes[node]['cls']

for fold in [0,1,2]:
    rs=rules.loc[(rules.study=='base')&(rules.fold==fold)].iloc[0]
    test=base.loc[base.fold==fold]
    for field,outcome in [('cart_rules','cart_all'),('surrogate_rules','rf_surrogate')]:
        tree=parse_tree(rs[field])
        replay=np.array([predict_tree(tree,row) for _,row in test.iterrows()])
        assert np.array_equal(replay,test[outcome].to_numpy()),(fold,field)
checks['independent_CART_and_surrogate_rule_replay_891_rows_each']=True

for study,model,tp,fp in [('base','rf_original',17,45),('growth','rf_original',15,33),
                          ('growth','rf_growth',16,32),('size_002','rf_original',13,33)]:
    row=m.loc[(m.study==study)&(m.prediction==model)].iloc[0]
    assert int(row.tp)==tp and int(row.fp)==fp
f=m.loc[(m.study=='base')&(m.prediction=='rf_surrogate')].iloc[0]
assert int(f.tp)==48 and int(f.fn)==14 and int(f.fp)==18 and int(f.tn)==811
assert f.balanced_agreement<.9 and f.agreement_on_target_1<.9
checks['headline_counts_and_failed_thresholds']=True

local=pd.read_csv(R/'results/local_v1_predictions.csv')
x=pd.read_csv(R/'data/cohort.csv').set_index('lake_uid')
for fold in [0,1,2]:
    test=local.loc[local.fold==fold]
    package=joblib.load(R/f'models/local_v1_fold{fold}_RF_7.joblib')
    prediction=package['model'].predict(x.loc[test.lake_uid,package['features']])
    assert np.array_equal(prediction,test.RF_7.to_numpy())
checks['supplementary_local_saved_RF_reload_891_rows']=True
assert json.loads((R/'data/provenance/asset_reload_check.json').read_text())['status']=='FAILED_RELOAD_QUARANTINED'
checks['failed_GEE_asset_reload_disclosed']=True
for name,low,high in [('main',6,8),('ai_use',1,2)]:
    reader=PdfReader(R/'report'/f'{name}.pdf')
    assert low<=len(reader.pages)<=high
    text='\n'.join(page.extract_text() or '' for page in reader.pages)
    assert '??' not in text
    assert all(len((page.extract_text() or '').split())>100 for page in reader.pages)
    checks[name+'_PDF_pages']=len(reader.pages)
assert re.search(r'H3[^.\n]*unassessed',(R/'README.md').read_text())
checks['human_followup_not_fabricated']=True
checks['frozen_cohort_sha256']=hashlib.sha256((R/'data/cohort.csv').read_bytes()).hexdigest()
(R/'results/final_verification.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks,indent=2))
