#!/usr/bin/env python3
"""Validate gated Code Editor exports and summarize the 20 pre-registered draws."""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from pathlib import Path

SEEDS = list(range(20261201, 20261221))
MODELS = ['rf_original', 'cart_all', 'cart_area', 'cart_area_stump', 'rf_area']
FEATURES = ['log_area','elevation_m','surround_slope_deg','warm_temp_c',
            'annual_precip_mm','modis_lst_c','modis_snow_freq']


def read(p):
    with p.open(newline='') as f:
        return list(csv.DictReader(f))


def write(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def check(ok, message):
    if not ok:
        raise RuntimeError('STOP: ' + message)


def n(row, key):
    return int(row[key])


def divide(a, b):
    return a/b if b else None


def confusion(rows, target, prediction):
    vals = [0, 0, 0, 0]
    for p in rows:
        a, b = n(p, target), n(p, prediction)
        check(a in [0, 1] and b in [0, 1], 'nonbinary decision')
        vals[a*2+b] += 1
    tn, fp, fn, tp = vals
    recall, neg = divide(tp, tp+fn), divide(tn, tn+fp)
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, flags=tp+fp,
                recall=recall, precision=divide(tp,tp+fp),
                balanced_accuracy=(recall+neg)/2 if recall is not None and neg is not None else None,
                overall=(tn+tp)/sum(vals))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--exports', type=Path, default=Path(__file__).resolve().parent/'exports')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent/'analysis')
    parser.add_argument('--references', type=Path, default=Path(__file__).resolve().parent.parent/'dec9_extensions')
    parser.add_argument('--base-only', action='store_true', help='Validate the base export before requiring the 20 variants')
    args = parser.parse_args()
    r, out = args.repo, args.output
    refs = {
        'archive': ('archive_predictions_snapshot.csv', r/'data/archive/GLO2024_out_of_fold_predictions.csv'),
        'predictions': ('predictions_reference_snapshot.csv', r/'data/reconciled/GLO2024_reconciled_20261127_predictions_complete.csv'),
        'training': ('training_reference_snapshot.csv', r/'data/reconciled/GLO2024_reconciled_20261127_training.csv'),
    }
    validation = json.loads((args.references/'task_a_validation.json').read_text())['sources']
    source_rows = {}
    for key,(name,original) in refs.items():
        path = args.references/name if (args.references/name).exists() else original
        check(hashlib.sha256(path.read_bytes()).hexdigest()==validation[key]['sha256'], 'reference SHA256 differs from Task A: '+str(path))
        source_rows[key] = read(path)
    expected = {p['lake_uid']: p for p in source_rows['archive']}
    frozen = {p['lake_uid']: p for p in source_rows['predictions'] if p['study']=='base'}
    base_train = [p for p in source_rows['training'] if p['study']=='base']
    run_seeds = [] if args.base_only else SEEDS
    paths = [args.exports/'dec9_sampling_base_20261110.csv'] + [args.exports/f'dec9_sampling_variant_{s}.csv' for s in run_seeds]
    missing = [str(p) for p in paths if not p.is_file()]
    check(not missing, 'missing exports: ' + ', '.join(missing))
    inputs = []
    for seed, path in zip([20261110]+run_seeds, paths):
        rows = read(path)
        check(all(n(x,'sampling_seed')==seed and n(x,'forest_seed')==20261110 for x in rows), f'seed metadata differs: {path.name}')
        p = [x for x in rows if x['record_type']=='prediction']
        t = [x for x in rows if x['record_type']=='training']
        rules = [x for x in rows if x['record_type']=='rules']
        check(len(p)==891 and len({x['lake_uid'] for x in p})==891 and {x['lake_uid'] for x in p}==set(expected), f'{seed}: prediction cohort differs')
        check(sum(n(x,'match_y') for x in p)==32, f'{seed}: listed count differs')
        for x in p:
            y = frozen[x['lake_uid']]
            for key in ['fold','match_y','basin','era_cell','block_id']:
                check(x[key]==y[key], f'{seed}: {key} changed')
            for key in FEATURES:
                check(math.isclose(float(x[key]),float(y[key]),rel_tol=1e-12,abs_tol=1e-12), f'{seed}: {key} changed')
        check(len(rules)==3 and {n(x,'fold') for x in rules}=={0,1,2}, f'{seed}: missing rule fold')
        for fold, (ntest,nlisted,ntrain) in enumerate([(293,11,68),(304,11,68),(294,10,72)]):
            test = [x for x in p if n(x,'fold')==fold]
            train = [x for x in t if n(x,'held_out_fold')==fold]
            check(len(test)==ntest and sum(n(x,'match_y') for x in test)==nlisted, f'{seed}: fold sizes differ')
            check(len(train)==len({x['lake_uid'] for x in train})==ntrain, f'{seed}: training size differs')
            for key in ['lake_uid','era_cell','block_id']:
                check(not ({x[key] for x in train}&{x[key] for x in test}), f'{seed}: train/test {key} overlap')
            orig = [x for x in base_train if n(x,'held_out_fold')==fold]
            check({x['lake_uid'] for x in train if n(x,'match_y')==1}=={x['lake_uid'] for x in orig if n(x,'match_y')==1}, f'{seed}: listed training identities changed')
            for x in train:
                y=frozen[x['lake_uid']]
                check(x['basin']==y['basin'] and x['era_cell']==y['era_cell'] and x['match_y']==y['match_y'], f'{seed}: training metadata differs')
                for key in FEATURES:
                    check(math.isclose(float(x[key]),float(y[key]),rel_tol=1e-12,abs_tol=1e-12), f'{seed}: training {key} changed')
            rule = next(x for x in rules if n(x,'fold')==fold)
            check(set(rule['train_ids'].split('|'))=={x['lake_uid'] for x in train}, f'{seed}: rule manifest mismatch')
            if seed==20261110:
                check({x['lake_uid'] for x in train}=={x['lake_uid'] for x in orig}, 'base training identities differ')
        inputs.append((seed,p,t,rules,rows))
    seed,p,t,rules,rows=inputs[0]
    fc=confusion(p,'match_y','rf_original')
    sc=confusion(p,'rf_original','rf_surrogate')
    mismatches=[x['lake_uid'] for x in p if x['rf_original']!=expected[x['lake_uid']]['rf_class']]
    gate=dict(passed=(fc['tp']==17 and fc['flags']==62 and sc['tp']==48 and sc['fn']==14 and sc['fp']==18 and not mismatches),
              n=891,listed_found=fc['tp'],forest_flags=fc['flags'],flags_reproduced=sc['tp'],flags_missed=sc['fn'],flags_extra=sc['fp'],
              forest_prediction_mismatches=len(mismatches),training_ids_equal=True)
    check(gate['passed'], 'reproduction gate failed: '+json.dumps(gate))
    if args.base_only:
        out.mkdir(parents=True, exist_ok=True)
        with (out/'reproduction_gate.json').open('x') as handle:
            handle.write(json.dumps(gate,indent=2)+'\n')
        print(json.dumps(dict(status='base_gate_passed',gate=gate),indent=2))
        return
    metrics, conditions=[] , []
    for seed,p,t,rules,raw in inputs:
        item=dict(sampling_seed=seed,is_base=seed==20261110)
        for model in MODELS:
            c=confusion(p,'match_y',model)
            item.update({model+'_'+key:c[key] for key in ['tp','flags','fp','recall','precision','balanced_accuracy']})
        s=confusion(p,'rf_original','rf_surrogate')
        item.update(surrogate_overall_fidelity=s['overall'],surrogate_balanced_fidelity=s['balanced_accuracy'],
                    surrogate_flag_fidelity=s['recall'],surrogate_flags_reproduced=s['tp'],
                    surrogate_flags_missed=s['fn'],surrogate_flags_extra=s['fp'])
        item['surrogate_pass']=(s['balanced_accuracy'] is not None and s['recall'] is not None and s['balanced_accuracy']>=.90 and s['recall']>=.90)
        item['cart7_beats_area_cart']=item['cart_all_balanced_accuracy']>item['cart_area_balanced_accuracy']
        item['stump_ba_ge_forest']=item['cart_area_stump_balanced_accuracy']>=item['rf_original_balanced_accuracy']
        for rule in sorted(rules,key=lambda x:n(x,'fold')):
            fold=n(rule,'fold')+1
            text=rule['surrogate_rules']
            matches=re.findall(r'^\s*\d+\) ([\w]+)(<=|>)([-\d.eE+]+) ',text,re.M)
            areas=sorted({float(v) for f,op,v in matches if f=='log_area'})
            nonarea=sorted({f+op+v for f,op,v in matches if f!='log_area'})
            root=next(iter(matches),None)
            item[f'surrogate_fold{fold}_root_area_cutoff_km2']=math.exp(float(root[2])) if root and root[0]=='log_area' else None
            conditions.append(dict(sampling_seed=seed,is_base=seed==20261110,fold=fold,
                                   area_cutoffs_log_km2=json.dumps(areas),area_cutoffs_km2=json.dumps([math.exp(x) for x in areas]),
                                   non_area_conditions=json.dumps(nonarea),surrogate_rules=text))
        # Independent consistency check: never use EE aggregate percentages as authorities.
        for row in raw:
            if row['record_type']!='metric': continue
            group=p if row['fold']=='pooled' else [x for x in p if x['fold']==row['fold']]
            c=confusion(group,row['target'],row['prediction'])
            check(all(c[k]==n(row,k) for k in ['tp','tn','fp','fn']),f'{seed}: aggregate/per-lake count discrepancy')
        metrics.append(item)
    variants=[m for m in metrics if not m['is_base']]
    summary=[]
    for key in metrics[0]:
        if key in ['sampling_seed','is_base']:continue
        vals=[int(x[key]) if isinstance(x[key],bool) else x[key] for x in variants if x[key] is not None]
        summary.append(dict(metric=key,n_available=len(vals),n_runs=20,
                            minimum=min(vals) if vals else None,median=statistics.median(vals) if vals else None,
                            maximum=max(vals) if vals else None,mean=statistics.mean(vals) if vals else None,
                            sd_sample_ddof1=statistics.stdev(vals) if len(vals)>1 else None,
                            count_true=sum(vals) if isinstance(variants[0][key],bool) else None))
    # All requested checks pass before any analysis outputs are written.
    write(out/'runs_metrics.csv',metrics)
    write(out/'runs_summary.csv',summary)
    write(out/'runs_surrogate_conditions.csv',conditions)
    for seed,p,t,rules,raw in inputs:
        label='base' if seed==20261110 else 'seed'
        write(out/'per_run_predictions'/f'{label}_{seed}.csv',p)
        write(out/'training_samples'/f'{label}_{seed}.csv',t)
    with (out/'reproduction_gate.json').open('x') as handle:
        handle.write(json.dumps(gate,indent=2)+'\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,6),sharey=True,layout='constrained')
    yy=list(range(21))
    labels=['Base 20261110']+[str(s) for s in SEEDS]
    axes[0].scatter([m['rf_original_tp'] for m in metrics],yy,c=['#c75e37']+['#24667b']*20)
    axes[1].scatter([100*m['surrogate_flag_fidelity'] if m['surrogate_flag_fidelity'] is not None else float('nan') for m in metrics],yy,c=['#c75e37']+['#24667b']*20)
    axes[0].set_yticks(yy,labels)
    axes[0].invert_yaxis()
    axes[0].set_xlabel('Listed lakes found (of 32)')
    axes[1].set_xlabel('Flag fidelity (%)')
    axes[1].axvline(90,color='#777777',linestyle='--',linewidth=1,label='90% threshold')
    axes[1].legend(frameon=False)
    for ax in axes:
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='x',alpha=.2)
    fig.savefig(out/'runs_dot_plot.png',dpi=180)
    plt.close(fig)
    print(json.dumps(dict(status='done',n_variants=20,gate=gate,
                          surrogate_passes=sum(x['surrogate_pass'] for x in variants),
                          cart7_beats_area_cart=sum(x['cart7_beats_area_cart'] for x in variants),
                          stump_ba_ge_forest=sum(x['stump_ba_ge_forest'] for x in variants)),indent=2))


if __name__=='__main__':
    main()
