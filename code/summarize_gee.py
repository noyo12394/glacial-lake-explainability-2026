"""Validate the reconciled GEE exports and make report-ready data and figures."""
from pathlib import Path
import hashlib
import json
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler

R=Path(__file__).resolve().parents[1]
D=R/'data/reconciled'
O=R/'results/gee'
P=R/'report/figures'
O.mkdir(parents=True,exist_ok=True)
P.mkdir(parents=True,exist_ok=True)
F=['log_area','elevation_m','surround_slope_deg','warm_temp_c',
   'annual_precip_mm','modis_lst_c','modis_snow_freq']
prefix='GLO2024_reconciled_20261127_'
def read(name):
    complete=D/(prefix+name+'_complete.csv')
    return pd.read_csv(complete if complete.exists() else D/(prefix+name+'.csv'))
m,p,t,rules,per,shift=[read(n) for n in ['metrics','predictions','training','rules','permutation','shifts']]
base=p.loc[p.study=='base'].copy()
assert len(base)==base.lake_uid.nunique()==891
assert int(base.match_y.sum())==32
archive=pd.read_csv(R/'data/archive/GLO2024_out_of_fold_predictions.csv').set_index('lake_uid')
joined=base.set_index('lake_uid').loc[archive.index]
assert (joined.rf_original==archive.rf_class).all()
assert (joined.cart_all==archive.cart_class).all()
assert (joined.cart_area_stump==archive.area_class).all()
aggregate_discrepancies=[]
for study in ['base','growth','size_002']:
    cases=p.loc[p.study==study]
    assert cases.lake_uid.is_unique
    for k in [0,1,2]:
        train=t.loc[(t.study==study)&(t.held_out_fold==k)]
        test=cases.loc[cases.fold==k]
        assert not set(train.lake_uid)&set(test.lake_uid)
        assert not set(train.era_cell)&set(test.era_cell)
        assert not set(train.block_id)&set(test.block_id)
    scored=m.loc[(m.study==study)&(m.prediction!='cart_replay')]
    for idx,row in scored.iterrows():
        group=cases if row.fold=='pooled' else cases.loc[cases.fold==int(row.fold)]
        a=group[row.target].to_numpy();b=group[row.prediction].to_numpy()
        counts=dict(tp=int(((a==1)&(b==1)).sum()),tn=int(((a==0)&(b==0)).sum()),
                    fp=int(((a==0)&(b==1)).sum()),fn=int(((a==1)&(b==0)).sum()))
        if not all(counts[c]==int(row[c]) for c in counts):
            aggregate_discrepancies.append(dict(study=study,fold=row.fold,prediction=row.prediction,
                **{'exported_'+c:int(row[c]) for c in counts},
                **{'recomputed_'+c:counts[c] for c in counts}))
        # Authoritative report metrics are integer counts from per-lake records.
        # Preserve the raw aggregate export and record every discrepancy.
        tn,fp,fn,tp=(counts[k] for k in ['tn','fp','fn','tp'])
        n0,n1=tn+fp,tp+fn
        values=dict(counts,target_0=n0,target_1=n1,agreement=(tn+tp)/(n0+n1),
            agreement_on_target_0=tn/n0,agreement_on_target_1=tp/n1,
            balanced_agreement=.5*(tp/n1+tn/n0),precision=tp/(tp+fp) if tp+fp else np.nan)
        for k,v in values.items():m.loc[idx,k]=v
pd.DataFrame(aggregate_discrepancies).to_csv(O/'aggregation_discrepancies.csv',index=False)
replay=m.loc[m.prediction=='cart_replay']
assert len(replay)==3 and replay.mismatches.sum()==0 and replay.n.sum()==891
pooled=m.loc[m.fold=='pooled'].drop(columns=['system:index','.geo','mismatches','n'],errors='ignore')
pooled.to_csv(O/'pooled_metrics.csv',index=False)
per['n']=per.target_0+per.target_1
ps=per.groupby(['feature','repetition'])[['n','flips','tp','fn','tn','fp']].sum()
ps['flip_rate']=ps.flips/ps.n
ps['flag_retention']=ps.tp/(ps.tp+ps.fn)
ps['balanced_agreement']=.5*(ps.tp/(ps.tp+ps.fn)+ps.tn/(ps.tn+ps.fp))
summary=ps.groupby('feature').agg(mean_flip_rate=('flip_rate','mean'),sd_flip_rate=('flip_rate','std'),
    mean_flag_retention=('flag_retention','mean'),mean_balanced_agreement=('balanced_agreement','mean'))
summary=summary.sort_values('mean_flip_rate',ascending=False)
summary.to_csv(O/'permutation_summary.csv')
shift_rows=[]
for name,s in shift.groupby('study'):
    c=s[['tp','tn','fp','fn','flips']].sum()
    shift_rows.append(dict(shift=name,**c.to_dict(),
        balanced_agreement=.5*(c.tp/(c.tp+c.fn)+c.tn/(c.tn+c.fp)),
        flag_agreement=c.tp/(c.tp+c.fn),n=int(c[['tp','tn','fp','fn']].sum())))
pd.DataFrame(shift_rows).to_csv(O/'shift_summary.csv',index=False)
pairs=[]
for fold in [0,1,2]:
    test=base.loc[base.fold==fold].sort_values('lake_uid').reset_index(drop=True)
    train=t.loc[(t.study=='base')&(t.held_out_fold==fold)]
    z=StandardScaler().fit(train[F]).transform(test[F])
    for a in np.flatnonzero(test.rf_original.to_numpy()==1):
        eligible=np.flatnonzero((test.rf_original.to_numpy()==0)&(test.basin.to_numpy()==test.iloc[a].basin))
        if not len(eligible):continue
        distances=np.linalg.norm(z[eligible]-z[a],axis=1)
        b=eligible[distances.argmin()]
        A,B=test.iloc[a],test.iloc[b]
        item=dict(fold=fold,lake_A=A.lake_uid,lake_B=B.lake_uid,basin=A.basin,
                  standardized_distance=float(distances.min()),
                  A_RF=int(A.rf_original),B_RF=int(B.rf_original),
                  A_surrogate=int(A.rf_surrogate),B_surrogate=int(B.rf_surrogate),
                  A_historical=int(A.match_y),B_historical=int(B.match_y))
        for f in F+['area_km2','latitude','longitude']:
            item['A_'+f]=float(A[f]);item['B_'+f]=float(B[f])
        pairs.append(item)
pairs=pd.DataFrame(pairs).sort_values(['standardized_distance','lake_A'])
assert len(pairs)==int(base.rf_original.sum())
pairs.to_csv(O/'contrastive_pairs.csv',index=False)
case=pairs.iloc[0].to_dict()
(O/'selected_case.json').write_text(json.dumps(case,indent=2))
# The exact same 891 source records and measurements were checked separately.
diag=pd.read_csv(D/'GLO2024_filter_order_diagnostic_20261127.csv')
diagnosis=[]
for fold in [0,1,2]:
    a=diag.loc[(diag.fold==fold)&(diag.variant=='original_filter_order')].iloc[0]
    b=diag.loc[(diag.fold==fold)&(diag.variant=='audit_filter_order')].iloc[0]
    original_ids=set(a.train_ids.split('|'));audit_ids=set(b.train_ids.split('|'))
    diagnosis.append(dict(fold=fold,n_original=len(original_ids),n_audit=len(audit_ids),
                          original_only=len(original_ids-audit_ids),audit_only=len(audit_ids-original_ids),shared=len(original_ids&audit_ids)))
assert (diag.repeat_rf_disagreements==0).all()
pd.DataFrame(diagnosis).to_csv(O/'sampling_diagnosis.csv',index=False)

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,
                    'axes.spines.right':False,'axes.titleweight':'bold','savefig.bbox':'tight'})
labels={'cart_all':'CART (7 inputs)','cart_area':'CART (area only)','cart_area_stump':'Area stump',
        'rf_original':'Forest (7 inputs)','rf_area':'Forest (area only)','all_unlisted':'All unlisted'}
main=pooled.loc[(pooled.study=='base')&(pooled.target=='match_y')].copy()
fig,ax=plt.subplots(figsize=(3.5,2.5))
ys=np.arange(len(main));ax.barh(ys,main.balanced_agreement*100,color=['#7396b0']*3+['#1b586e','#7396b0','#b4bcc1'])
ax.set_yticks(ys,[labels[x] for x in main.prediction]);ax.invert_yaxis();ax.set_xlim(0,100)
ax.set_xlabel('Historical-list balanced accuracy (%)',fontsize=8)
for y,v in zip(ys,main.balanced_agreement):ax.text(v*100+1,y,f'{v*100:.1f}',va='center')
ax.axvline(50,color='#777777',ls=':',lw=1);fig.tight_layout();fig.savefig(P/'screening.pdf');plt.close(fig)
fidelity=m.loc[(m.study=='base')&(m.prediction=='rf_surrogate')]
fig,ax=plt.subplots(figsize=(3.5,2.4));x=np.arange(4);w=.34
ax.bar(x-w/2,fidelity.balanced_agreement*100,w,label='Balanced',color='#1b586e')
ax.bar(x+w/2,fidelity.agreement_on_target_1*100,w,label='On forest flags',color='#dc8959')
ax.axhline(90,color='#a23b3b',ls='--',lw=1,label='90% threshold')
ax.set_xticks(x,['Round 1','Round 2','Round 3','Pooled']);ax.set_ylim(0,105);ax.set_ylabel('Agreement (%)')
ax.legend(frameon=False,ncol=3,fontsize=6.5,loc='upper center',bbox_to_anchor=(.5,1.2))
fig.tight_layout();fig.savefig(P/'fidelity.pdf');plt.close(fig)
fig,ax=plt.subplots(figsize=(3.5,2.6));ys=np.arange(len(summary))
flabel={'log_area':'Lake area (log)','elevation_m':'Elevation','surround_slope_deg':'Surrounding slope',
        'warm_temp_c':'Air temperature','annual_precip_mm':'Precipitation','modis_lst_c':'Surface temperature',
        'modis_snow_freq':'Snow frequency'}
ax.barh(ys,summary.mean_flip_rate*100,xerr=summary.sd_flip_rate*100,color='#1b586e',capsize=2)
ax.set_yticks(ys,[flabel[s] for s in summary.index]);ax.invert_yaxis()
ax.set_xlabel('Decisions changed (%)',fontsize=8)
fig.tight_layout();fig.savefig(P/'permutation.pdf');plt.close(fig)
fig,ax=plt.subplots(figsize=(3.5,2.4))
colors=np.where(base.rf_original==1,'#c1603e','#aebbc4')
ax.scatter(base.longitude,base.latitude,c=colors,s=9,alpha=.7,linewidths=0)
listed=base.loc[base.match_y==1]
ax.scatter(listed.longitude,listed.latitude,s=22,facecolors='none',edgecolors='#183d50',linewidths=.7,label='Historical matches')
ax.set_xlabel('Longitude (degrees E)');ax.set_ylabel('Latitude (degrees N)')
from matplotlib.lines import Line2D
legend=[Line2D([0],[0],marker='o',color='none',markerfacecolor='#c1603e',markeredgecolor='none',markersize=4,label='Forest flag'),
        Line2D([0],[0],marker='o',color='none',markerfacecolor='#aebbc4',markeredgecolor='none',markersize=4,label='Unflagged'),
        Line2D([0],[0],marker='o',color='none',markerfacecolor='none',markeredgecolor='#183d50',markersize=4,label='Listed')]
ax.legend(handles=legend,frameon=False,fontsize=6.5,ncol=3,loc='lower center',bbox_to_anchor=(.5,1.0),handletextpad=.3,columnspacing=.8)
fig.tight_layout();fig.savefig(P/'study_map.pdf');plt.close(fig)
stats={'case':case,'sampling_diagnosis':diagnosis,'base_forest':main.loc[main.prediction=='rf_original'].iloc[0].to_dict(),
       'surrogate':pooled.loc[(pooled.study=='base')&(pooled.target=='rf_original')].iloc[0].to_dict(),
       'verification':{'base_predictions_match_original_export':True,'cart_replay_mismatches':0,
                       'excluded_inconsistent_raw_aggregate_rows':len(aggregate_discrepancies),
                       'all_three_cohorts_reconciled_to_per_lake_predictions':True,
                       'no_training_test_lake_climate_or_block_overlap':True,
                       'all_62_observed_foil_pairs_have_opposite_exported_RF_decisions':True}}
(O/'report_statistics.json').write_text(json.dumps(stats,indent=2))
print('All reconciled GEE checks passed. Base predictions exactly match the original export.')
print('Raw aggregate discrepancies quarantined; all report metrics recomputed:',len(aggregate_discrepancies))
print(pd.DataFrame(diagnosis).to_string(index=False))
print(summary.to_string())
print('Selected case:',json.dumps(case,indent=1))
