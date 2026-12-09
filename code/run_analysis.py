"""Reproducible local follow-up to two archived Earth Engine runs.

This is a separately versioned scikit-learn implementation, NOT a replication
of SMILE or evidence about why the historical Earth Engine runs differed.
Run from anywhere: python code/run_analysis.py
"""
from pathlib import Path
import hashlib
import json
import platform
import sys
import warnings

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results'
MODELS = ROOT / 'models'
SEED = 20261110
FEATURES = ['log_area', 'elevation_m', 'surround_slope_deg', 'warm_temp_c',
            'annual_precip_mm', 'modis_lst_c', 'modis_snow_freq']
REPEATS = 20
for directory in [OUT, MODELS]:
    directory.mkdir(parents=True, exist_ok=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sample_key(uid):
    return hashlib.sha256(f'{SEED}|{uid}'.encode()).hexdigest()


def training_rows(cohort, fold):
    test = cohort.loc[cohort.fold == fold]
    pool = cohort.loc[(cohort.fold != fold) &
                      ~cohort.era_cell.isin(test.era_cell)].copy()
    parts = []
    for basin in ['Koshi', 'Gandaki', 'Karnali']:
        rows = pool.loc[pool.basin == basin]
        positive = rows.loc[rows.match_y == 1]
        negative = rows.loc[rows.match_y == 0].copy()
        negative['sample_key'] = negative.lake_uid.map(sample_key)
        negative = negative.sort_values(['sample_key', 'lake_uid']).head(3 * len(positive))
        parts += [positive, negative.drop(columns='sample_key')]
    train = pd.concat(parts).sort_values('lake_uid').reset_index(drop=True)
    assert not set(train.lake_uid) & set(test.lake_uid)
    assert not set(train.era_cell) & set(test.era_cell)
    assert not set(train.block_id) & set(test.block_id)
    assert not set(train.prior_id.dropna()) & set(test.prior_id.dropna())
    assert set(train.match_y) == {0, 1}
    return train, test.copy(), len(pool)


def tree(leaves):
    return DecisionTreeClassifier(max_leaf_nodes=leaves, min_samples_leaf=3,
                                  criterion='gini', random_state=SEED)


def forest(nfeatures):
    # Explicitly specified local settings. SMILE bagging and splitting differ.
    return RandomForestClassifier(n_estimators=100, min_samples_leaf=3,
                                  max_leaf_nodes=32, max_features=max(1, int(np.sqrt(nfeatures))),
                                  bootstrap=True, max_samples=0.5,
                                  criterion='gini', random_state=SEED, n_jobs=1)


def score(y_true, y_pred, **meta):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    n0, n1 = int(tn + fp), int(tp + fn)
    a0 = tn / n0 if n0 else np.nan
    a1 = tp / n1 if n1 else np.nan
    return dict(meta, n=n0+n1, target_0=n0, target_1=n1, tn=int(tn), fp=int(fp),
                fn=int(fn), tp=int(tp), agreement=(tn+tp)/(n0+n1),
                agreement_on_target_0=a0, agreement_on_target_1=a1,
                balanced_agreement=(a0+a1)/2,
                precision=tp/(tp+fp) if tp+fp else np.nan)


def compare_archive():
    old = pd.read_csv(ROOT/'data/archive/GLO2024_weak_label_metrics.csv')
    pred = pd.read_csv(ROOT/'data/archive/GLO2024_out_of_fold_predictions.csv')
    now = pd.read_csv(ROOT/'data/archive/GLO2024_model_audit_metrics.csv')
    output = []
    for model, col in [('CART', 'cart_class'), ('RandomForest', 'rf_class'), ('AreaOnly', 'area_class')]:
        actual = score(pred.match_y, pred[col], run='GEE_2026_11_10', model=model,
                       target='historical_list', fold='pooled')
        for count in ['tp', 'fp', 'tn', 'fn']:
            assert actual[count] == old.loc[old.model == model, count].sum()
        output.append(actual)
    mapping = {'cart_all':'CART', 'rf_original':'RandomForest',
               'cart_area':'AreaOnly_8leaves', 'cart_area_stump':'AreaOnly'}
    for _, row in now.loc[(now.fold == 'pooled') & (now.target == 'match_y')].iterrows():
        if row.prediction not in mapping:
            continue
        tp, fp = int(row.flags_in_target_1), int(row.flags_in_target_0)
        target = np.r_[np.ones(int(row.target_1)), np.zeros(int(row.target_0))]
        prediction = np.r_[np.ones(tp), np.zeros(int(row.target_1)-tp),
                           np.ones(fp), np.zeros(int(row.target_0)-fp)]
        output.append(score(target, prediction, run='GEE_2026_11_27',
                            model=mapping[row.prediction], target='historical_list', fold='pooled'))
    pd.DataFrame(output).to_csv(OUT/'archived_run_comparison.csv', index=False)
    # Validate the pooled audit values against the actual fold numerators.
    for _, pooled in now.loc[now.fold == 'pooled'].iterrows():
        folds = now.loc[(now.fold != 'pooled') & (now.target == pooled.target) &
                        (now.prediction == pooled.prediction)]
        for col in ['target_0', 'target_1', 'flags_in_target_0', 'flags_in_target_1']:
            assert int(folds[col].sum()) == int(pooled[col])


def experiment(cohort, name, growth=False, explain=False):
    rows, metrics, manifests, counts, perm, rules, pairs, shifts = [], [], [], [], [], [], [], []
    ids = []
    for fold in [0, 1, 2]:
        train, test, npool = training_rows(cohort, fold)
        ids += test.lake_uid.tolist()
        counts.append(dict(experiment=name, fold=fold, train_pool=npool, train_n=len(train),
                           train_positive=int(train.match_y.sum()), test_n=len(test),
                           test_positive=int(test.match_y.sum())))
        # Stable row selection even if the input CSV is reordered.
        reordered, _, _ = training_rows(cohort.iloc[::-1], fold)
        assert train.lake_uid.tolist() == reordered.lake_uid.tolist()
        manifests += [dict(experiment=name, fold=fold, lake_uid=u, role='train') for u in train.lake_uid]
        manifests += [dict(experiment=name, fold=fold, lake_uid=u, role='test') for u in test.lake_uid]
        x, xt, y = train[FEATURES], test[FEATURES], train.match_y
        specs = {'CART_7': (tree(8), FEATURES),
                 'CART_area_8': (tree(8), ['log_area']),
                 'CART_area_stump': (tree(2), ['log_area']),
                 'RF_7': (forest(7), FEATURES),
                 'RF_area': (forest(1), ['log_area'])}
        if growth:
            specs['RF_7_growth'] = (forest(8), FEATURES+['area_change_pct_2017_2024'])
        pred = test[['lake_uid', 'basin', 'block_id', 'fold', 'match_y', 'area_km2',
                     'latitude', 'longitude']].copy()
        fitted = {}
        for modelname, (model, columns) in specs.items():
            model.fit(train[columns], y)
            fitted[modelname] = model
            pred[modelname] = model.predict(test[columns])
            if modelname == 'RF_7':
                pred['RF_label_score'] = model.predict_proba(xt)[:, 1]
                # Repeat fit on the SAME rows as a practical reproducibility check.
                repeated = forest(7).fit(x, y)
                assert np.array_equal(model.predict_proba(xt), repeated.predict_proba(xt))
            metrics.append(score(test.match_y, pred[modelname], experiment=name,
                                 fold=str(fold), model=modelname, target='historical_list'))
            joblib.dump(dict(model=model, features=columns,
                             training_ids=train.lake_uid.tolist(),
                             source_sha256=sha(ROOT/'data/cohort.csv')),
                        MODELS/f'{name}_fold{fold}_{modelname}.joblib')
        rf = fitted['RF_7']
        surrogate = tree(4).fit(x, rf.predict(x))
        pred['RF_surrogate_4'] = surrogate.predict(xt)
        pred['all_unlisted'] = 0
        metrics.append(score(pred.RF_7, pred.RF_surrogate_4, experiment=name,
                             fold=str(fold), model='RF_surrogate_4', target='RF_7'))
        metrics.append(score(test.match_y, pred.all_unlisted, experiment=name,
                             fold=str(fold), model='all_unlisted', target='historical_list'))
        joblib.dump(dict(model=surrogate, features=FEATURES), MODELS/f'{name}_fold{fold}_surrogate.joblib')
        ruletext = export_text(surrogate, feature_names=FEATURES, decimals=6)
        (OUT/f'{name}_fold{fold}_surrogate.txt').write_text(ruletext)
        rules.append(dict(fold=fold, used_features=[FEATURES[j] for j in sorted(set(surrogate.tree_.feature)-{-2})],
                          rules=ruletext, leaves=int(surrogate.get_n_leaves())))
        if explain:
            for j, feature in enumerate(FEATURES):
                for repeat in range(REPEATS):
                    rng = np.random.default_rng(SEED+10000*fold+100*j+repeat)
                    perturbed = xt.copy()
                    perturbed[feature] = rng.permutation(perturbed[feature].to_numpy())
                    p = rf.predict(perturbed)
                    s = score(pred.RF_7, p)
                    perm.append(dict(fold=fold, feature=feature, repeat=repeat,
                                     n=len(p), flips=int(np.sum(p != pred.RF_7)),
                                     rf_flag_n=int(pred.RF_7.sum()),
                                     missed_rf_flags=s['fn'],
                                     historical_ba=score(test.match_y, p)['balanced_agreement']))
            # Observed foil from the SAME held-out fold and fitted forest.
            # Distance scaling is learned from training measurements only.
            scaler = StandardScaler().fit(x)
            z = scaler.transform(xt)
            for pos in np.flatnonzero(pred.RF_7.to_numpy() == 1):
                candidate = np.flatnonzero((pred.RF_7.to_numpy() == 0) &
                                           (test.basin.to_numpy() == test.iloc[pos].basin))
                scope = 'same basin and fold'
                if not len(candidate):
                    candidate = np.flatnonzero(pred.RF_7.to_numpy() == 0)
                    scope = 'same fold; no same-basin foil available'
                if not len(candidate):
                    continue
                distance = np.linalg.norm(z[candidate]-z[pos], axis=1)
                foil = candidate[int(np.argmin(distance))]
                a, b = test.iloc[pos], test.iloc[foil]
                assert rf.predict(test.iloc[[pos]][FEATURES])[0] == 1
                assert rf.predict(test.iloc[[foil]][FEATURES])[0] == 0
                item = dict(fold=fold, lake_A=a.lake_uid, lake_B=b.lake_uid,
                            basin=a.basin, comparison_scope=scope,
                            standardized_distance=float(distance.min()),
                            A_RF=1, B_RF=0,
                            A_surrogate=int(pred.iloc[pos].RF_surrogate_4),
                            B_surrogate=int(pred.iloc[foil].RF_surrogate_4),
                            A_historical=int(a.match_y), B_historical=int(b.match_y),
                            A_score=float(pred.iloc[pos].RF_label_score),
                            B_score=float(pred.iloc[foil].RF_label_score))
                for feature in FEATURES+['area_km2', 'latitude', 'longitude']:
                    item['A_'+feature] = float(a[feature])
                    item['B_'+feature] = float(b[feature])
                pairs.append(item)
            for shift, dt, mult in [('air_plus_1C', 1, 1), ('rain_plus_10pct', 0, 1.1),
                                    ('combined', 1, 1.1)]:
                shifted = xt.copy()
                shifted['warm_temp_c'] += dt
                shifted['annual_precip_mm'] *= mult
                rp, sp = rf.predict(shifted), surrogate.predict(shifted)
                outside = ((shifted < x.min()) | (shifted > x.max())).any(axis=1)
                shifts += [dict(fold=fold, shift=shift, lake_uid=u,
                                RF_before=int(a), RF_after=int(b), surrogate_after=int(c),
                                outside_training_ranges=bool(d))
                           for u,a,b,c,d in zip(test.lake_uid,pred.RF_7,rp,sp,outside)]
        rows.append(pred)
    assert len(ids) == len(set(ids)) == len(cohort)
    pooled = pd.concat(rows).sort_values('lake_uid')
    for col in [k for k in specs]+['all_unlisted', 'RF_surrogate_4']:
        target = 'RF_7' if col == 'RF_surrogate_4' else 'historical_list'
        y = pooled.RF_7 if target == 'RF_7' else pooled.match_y
        metrics.append(score(y, pooled[col], experiment=name, fold='pooled', model=col, target=target))
    pooled.to_csv(OUT/f'{name}_predictions.csv', index=False)
    pd.DataFrame(metrics).to_csv(OUT/f'{name}_metrics.csv', index=False)
    pd.DataFrame(manifests).to_csv(OUT/f'{name}_training_manifest.csv', index=False)
    pd.DataFrame(counts).to_csv(OUT/f'{name}_fold_counts.csv', index=False)
    (OUT/f'{name}_surrogate_rules.json').write_text(json.dumps(rules, indent=2))
    if explain:
        pd.DataFrame(perm).to_csv(OUT/'permutation_detail.csv', index=False)
        pd.DataFrame(pairs).sort_values('standardized_distance').to_csv(OUT/'contrastive_pairs.csv', index=False)
        pd.DataFrame(shifts).to_csv(OUT/'constructed_shift_predictions.csv', index=False)
        permframe = pd.DataFrame(perm)
        grouped = permframe.groupby(['feature','repeat'])[['flips','n','missed_rf_flags','rf_flag_n']].sum()
        grouped['flip_rate'] = grouped.flips/grouped.n
        grouped['flag_retention'] = 1-grouped.missed_rf_flags/grouped.rf_flag_n
        perm_summary = grouped.groupby('feature').agg(
            mean_flip_rate=('flip_rate','mean'), sd_flip_rate=('flip_rate','std'),
            mean_flag_retention=('flag_retention','mean')).sort_values('mean_flip_rate',ascending=False)
        perm_summary.to_csv(OUT/'permutation_summary.csv')
        shiftframe = pd.DataFrame(shifts)
        shiftmetrics=[]
        for shift, group in shiftframe.groupby('shift'):
            sm=score(group.RF_after, group.surrogate_after, shift=shift)
            sm.update(flips=int((group.RF_before!=group.RF_after).sum()),
                      flags_before=int(group.RF_before.sum()), flags_after=int(group.RF_after.sum()),
                      outside_training_ranges=int(group.outside_training_ranges.sum()))
            shiftmetrics.append(sm)
        pd.DataFrame(shiftmetrics).to_csv(OUT/'constructed_shift_metrics.csv',index=False)
    return pd.DataFrame(metrics)


def main():
    path=ROOT/'data/cohort.csv'
    data=pd.read_csv(path).sort_values('lake_uid').reset_index(drop=True)
    assert len(data)==data.lake_uid.nunique()==891
    assert int(data.match_y.sum())==32
    assert data[FEATURES].notna().all().all()
    assert np.isfinite(data[FEATURES]).all().all()
    assert np.allclose(data.log_area,np.log(data.area_km2),rtol=0,atol=1e-12)
    compare_archive()
    metrics=experiment(data,'local_v1',explain=True)
    paired=data.loc[data.area2017>0].copy()
    paired['area_change_pct_2017_2024']=(paired.area_km2/paired.area2017-1)*100
    experiment(paired,'growth_paired',growth=True)
    experiment(data.loc[data.area_km2>=0.02].copy(),'size_002')
    config=dict(run_id='local_v1_20261127',source_sha256=sha(path),seed=SEED,
                n=891,n_listed=32,n_growth=len(paired),n_size_002=int((data.area_km2>=.02).sum()),
                features=FEATURES,training_selection='SHA256(seed|lake_uid), 3 comparisons per positive within basin',
                backend='scikit-learn; separately versioned follow-up, not SMILE reproduction',
                rf=dict(trees=100,min_leaf=3,max_leaves=32,max_features=2,bootstrap=True,max_samples=.5),
                cart=dict(max_leaves=8,min_leaf=3),surrogate=dict(max_leaves=4,min_leaf=3),
                fidelity_thresholds=dict(balanced_agreement=.90,agreement_on_flagged=.90),
                permutation_repeats=REPEATS,python=platform.python_version(),
                numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__,joblib=joblib.__version__,
                safeguards=['unique test IDs','no train/test ID, climate-cell, spatial-block or prior-ID overlap',
                            'input-order invariant training manifests','identical repeated RF fits',
                            'archive metric reconciliation','all contrastive decisions re-evaluated'])
    (OUT/'run_manifest.json').write_text(json.dumps(config,indent=2))
    print(metrics.loc[metrics.fold=='pooled'].to_string(index=False))
    print('Growth and size checks completed. Three explanation methods computed.')


if __name__=='__main__':
    main()
