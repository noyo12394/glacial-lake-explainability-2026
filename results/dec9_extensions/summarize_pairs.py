#!/usr/bin/env python3
"""Task A: frozen Earth Engine exports only; never fit a model or edit sources."""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

F = ['log_area', 'elevation_m', 'surround_slope_deg', 'warm_temp_c',
     'annual_precip_mm', 'modis_lst_c', 'modis_snow_freq']
LABELS = ['Log area', 'Elevation', 'Surrounding slope', 'Air temperature',
          'Precipitation', 'Surface temperature', 'Snow frequency']
PREFIX = 'GLO2024_reconciled_20261127_'


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    if path.exists():
        raise FileExistsError(f'Refusing to overwrite {path}')
    with path.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def check(condition, message):
    if not condition:
        raise RuntimeError('STOP: ' + message)


def num(row, col):
    x = float(row[col])
    check(math.isfinite(x), f'nonfinite {col}')
    return x


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    r, out = args.repo, args.output
    paths = {
        'snapshot': r/'data/archive/GLO2024_inputs_snapshot_20261127.csv',
        'fold_counts': r/'data/archive/GLO2024_fold_counts.csv',
        'predictions': r/f'data/reconciled/{PREFIX}predictions_complete.csv',
        'training': r/f'data/reconciled/{PREFIX}training.csv',
        'rules': r/f'data/reconciled/{PREFIX}rules.csv',
        'archive': r/'data/archive/GLO2024_out_of_fold_predictions.csv',
        'pairs': r/'results/gee/contrastive_pairs.csv',
    }
    sources = {k: read(p) for k, p in paths.items()}
    base = [p for p in sources['predictions'] if p['study'] == 'base']
    train = [p for p in sources['training'] if p['study'] == 'base']
    rules = {int(p['fold']): p for p in sources['rules'] if p['study'] == 'base'}
    byid = {p['lake_uid']: p for p in base}
    snapshot = {p['lake_uid']: p for p in sources['snapshot']}
    check(len(base) == len(byid) == 891, 'base must have 891 unique lakes')
    check(sum(int(p['match_y']) for p in base) == 32, 'base listed count differs')
    check(sum(int(p['rf_original']) for p in base) == 62, 'base forest flags differ')
    archive = {p['lake_uid']: p for p in sources['archive']}
    check(set(archive) == set(byid), 'archived base lake IDs differ')
    check(all(p['rf_original'] == archive[uid]['rf_class'] for uid, p in byid.items()),
          'archived forest predictions differ')
    for p in base:
        s = snapshot[p['lake_uid']]
        for key in ['fold', 'match_y', 'basin', 'era_cell', 'block_id']:
            check(p[key] == s[key], f'snapshot {key} mismatch: {p["lake_uid"]}')
        for key in F + ['area_km2']:
            check(math.isclose(num(p, key), num(s, key), rel_tol=1e-12, abs_tol=1e-12),
                  f'snapshot {key} mismatch: {p["lake_uid"]}')
    standards, cutoffs, pairs = [], {}, []
    for fold, (ntest, nlisted, ntrain) in enumerate([(293, 11, 68), (304, 11, 68), (294, 10, 72)]):
        test = sorted([p for p in base if int(p['fold']) == fold], key=lambda p: p['lake_uid'])
        sample = [p for p in train if int(p['held_out_fold']) == fold]
        check(len(test) == ntest and sum(int(p['match_y']) for p in test) == nlisted,
              f'fold {fold+1} test sizes differ')
        check(len(sample) == len({p['lake_uid'] for p in sample}) == ntrain,
              f'fold {fold+1} training size differs')
        check(set(rules[fold]['train_ids'].split('|')) == {p['lake_uid'] for p in sample},
              f'fold {fold+1} rule/training identities differ')
        for key in ['lake_uid', 'era_cell', 'block_id']:
            check(not ({p[key] for p in sample} & {p[key] for p in test}),
                  f'fold {fold+1} train/test {key} overlap')
        for p in sample:
            s = snapshot[p['lake_uid']]
            for key in F:
                check(math.isclose(num(p, key), num(s, key), rel_tol=1e-12, abs_tol=1e-12),
                      f'fold {fold+1} training measurement mismatch')
        sd = {}
        for feature in F:
            vals = [num(p, feature) for p in sample]
            sd[feature] = statistics.pstdev(vals)
            check(sd[feature] > 0, f'zero training SD in fold {fold+1}: {feature}')
            standards.append(dict(fold=fold+1, fold_zero_based=fold, feature=feature,
                                  n_train=len(vals), mean=statistics.mean(vals),
                                  sd_population_ddof0=sd[feature]))
        match = re.search(r'^\s*2\) log_area<=([-\d.eE+]+) ', rules[fold]['surrogate_rules'], re.M)
        check(match is not None, f'fold {fold+1} surrogate has no root area cutoff')
        cutoffs[fold] = float(match.group(1))
        for a in test:
            if int(a['rf_original']) != 1:
                continue
            candidates = [b for b in test if b['basin'] == a['basin'] and int(b['rf_original']) == 0]
            check(bool(candidates), f'no eligible foil for {a["lake_uid"]}')
            def distance(b):
                return math.sqrt(sum(((num(a, f)-num(b, f))/sd[f])**2 for f in F))
            b = min(candidates, key=lambda b: (distance(b), b['lake_uid']))
            diffs = {f: (num(a, f)-num(b, f))/sd[f] for f in F}
            largest = max(F, key=lambda f: abs(diffs[f]))
            item = dict(lake_A=a['lake_uid'], lake_B=b['lake_uid'], basin=a['basin'],
                        fold=fold+1, fold_zero_based=fold, standardized_distance=distance(b),
                        largest_difference_input=largest,
                        A_listed=int(a['match_y']), B_listed=int(b['match_y']),
                        A_RF=1, B_RF=0, A_surrogate=int(a['rf_surrogate']),
                        B_surrogate=int(b['rf_surrogate']),
                        surrogate_flags_A=int(a['rf_surrogate']) == 1,
                        surrogate_reproduces_both_decisions=(int(a['rf_surrogate']) == 1 and int(b['rf_surrogate']) == 0),
                        A_area_larger_than_B=num(a, 'area_km2') > num(b, 'area_km2'),
                        identical_air_temperature_and_precipitation=(num(a, 'warm_temp_c') == num(b, 'warm_temp_c') and num(a, 'annual_precip_mm') == num(b, 'annual_precip_mm')),
                        same_era_cell=a['era_cell'] == b['era_cell'],
                        A_era_cell=a['era_cell'], B_era_cell=b['era_cell'],
                        surrogate_root_log_area_cutoff=cutoffs[fold],
                        surrogate_root_area_cutoff_km2=math.exp(cutoffs[fold]),
                        A_area_below_root_cutoff=num(a, 'log_area') < cutoffs[fold],
                        A_area_km2=num(a, 'area_km2'), B_area_km2=num(b, 'area_km2'),
                        delta_area_km2_A_minus_B=num(a, 'area_km2')-num(b, 'area_km2'))
            check(item['same_era_cell'] == item['identical_air_temperature_and_precipitation'],
                  f'ERA5 cell/value equivalence differs for {a["lake_uid"]}')
            for f in F:
                item['A_'+f] = num(a, f)
                item['B_'+f] = num(b, f)
                item['delta_'+f+'_A_minus_B'] = num(a, f)-num(b, f)
                item['standardized_delta_'+f+'_A_minus_B'] = diffs[f]
            pairs.append(item)
    pairs.sort(key=lambda p: (p['standardized_distance'], p['lake_A']))
    check(len(pairs) == 62, f'expected 62 pairs, found {len(pairs)}')
    closest = pairs[0]
    check((closest['lake_A'], closest['lake_B'], closest['fold']) ==
          ('GLO_87.29674_28.01237', 'GLO_87.29541_28.00554', 3) and
          round(closest['standardized_distance'], 3) == .590,
          f'Task A nearest-pair gate failed: {closest}')
    old = {p['lake_A']: p for p in sources['pairs']}
    check(len(old) == 62, 'existing pair export does not contain 62 unique flags')
    check(all(p['lake_B'] == old[p['lake_A']]['lake_B'] and
              math.isclose(p['standardized_distance'], float(old[p['lake_A']]['standardized_distance']),
                           rel_tol=1e-12, abs_tol=1e-12) for p in pairs),
          'rebuilt pairs disagree with existing export')
    counts = Counter(p['largest_difference_input'] for p in pairs)
    summary = [dict(category='largest_difference_input', metric=f, value=counts[f], unit='pairs') for f in F]
    metrics = {
        'pairs': 62,
        'surrogate_flags_A': sum(p['surrogate_flags_A'] for p in pairs),
        'surrogate_does_not_flag_A': sum(not p['surrogate_flags_A'] for p in pairs),
        'surrogate_reproduces_both_decisions': sum(p['surrogate_reproduces_both_decisions'] for p in pairs),
        'A_area_larger_than_B': sum(p['A_area_larger_than_B'] for p in pairs),
        'identical_air_temperature_and_precipitation': sum(p['identical_air_temperature_and_precipitation'] for p in pairs),
        'same_era_cell': sum(p['same_era_cell'] for p in pairs),
        'A_area_below_root_cutoff': sum(p['A_area_below_root_cutoff'] for p in pairs),
        'A_listed': sum(p['A_listed'] for p in pairs),
        'B_listed': sum(p['B_listed'] for p in pairs),
        'A_or_B_listed': sum(p['A_listed'] == 1 or p['B_listed'] == 1 for p in pairs),
        'A_and_B_listed': sum(p['A_listed'] == 1 and p['B_listed'] == 1 for p in pairs),
    }
    summary.extend(dict(category='count', metric=k, value=v, unit='pairs') for k, v in metrics.items())
    distances = [p['standardized_distance'] for p in pairs]
    for k, v in [('distance_min', min(distances)), ('distance_median', statistics.median(distances)), ('distance_max', max(distances))]:
        summary.append(dict(category='distance', metric=k, value=v, unit='training-standardized Euclidean distance'))
    # Scientific figure generated using a standard plotting library.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.5), layout='constrained')
    vals = [counts[f] for f in F]
    bars = ax.barh(LABELS, vals, color='#24667b')
    ax.invert_yaxis()
    ax.bar_label(bars, padding=4)
    ax.set_xlim(0, max(vals) * 1.18)
    ax.set_xlabel('Number of pairs (62 total)')
    ax.set_title('Largest absolute standardized difference')
    ax.spines[['top', 'right']].set_visible(False)
    ax.xaxis.get_major_locator().set_params(integer=True)
    for name in ['pairs_all62.csv', 'pairs_summary.csv', 'training_standardization.csv',
                 'pairs_largest_difference.png', 'task_a_validation.json']:
        check(not (out/name).exists(), f'refusing to overwrite {out/name}')
    write(out/'pairs_all62.csv', pairs)
    write(out/'pairs_summary.csv', summary)
    write(out/'training_standardization.csv', standards)
    fig.savefig(out/'pairs_largest_difference.png', dpi=180)
    plt.close(fig)
    evidence = dict(status='passed', n_pairs=62, closest_pair=closest,
                    all_pairs_match_archived_export=True,
                    sd_definition='population SD (ddof=0), matching original StandardScaler',
                    fold_numbering='fold is 1-based; fold_zero_based preserves source fold',
                    cutoff_definition='root log_area threshold from exported SMILE text; exp(threshold) in km2; exported precision retained',
                    sources={k: dict(path=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for k, p in paths.items()})
    (out/'task_a_validation.json').write_text(json.dumps(evidence, indent=2)+'\n')
    print(json.dumps(dict(status='done', closest_distance=closest['standardized_distance'],
                          largest_difference_counts=counts, counts=metrics), indent=2))


if __name__ == '__main__':
    main()
