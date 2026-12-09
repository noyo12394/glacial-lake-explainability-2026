#!/usr/bin/env python3
"""Create an explicitly archived-data fixture; this does not fit any model."""
import csv
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
OLD = OUT.parent/'dec9_extensions'
FEATURES = ['log_area','elevation_m','surround_slope_deg','warm_temp_c',
            'annual_precip_mm','modis_lst_c','modis_snow_freq']


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def convert(row):
    result = {k: float(row[k]) for k in FEATURES}
    result.update({k: row[k] for k in ['lake_uid','basin','era_cell','block_id']})
    for key in ['match_y','fold','held_out_fold','rf_original','rf_surrogate',
                'cart_all','cart_area','cart_area_stump','rf_area']:
        if row.get(key, '') != '':
            result[key] = int(row[key])
    for key in ['area_km2','latitude','longitude']:
        if row.get(key, '') != '':
            result[key] = float(row[key])
    return result


predictions = [convert(r) for r in read(OLD/'predictions_reference_snapshot.csv') if r['study']=='base']
training = [convert(r) for r in read(OLD/'training_reference_snapshot.csv') if r['study']=='base']
rules = [r for r in read(ROOT/'data/reconciled/GLO2024_reconciled_20261127_rules.csv') if r['study']=='base']
snapshot = {'folds': []}
for fold in range(3):
    rule = next(r for r in rules if int(r['fold'])==fold)
    snapshot['folds'].append(dict(fold=fold,
        predictions=[r for r in predictions if r['fold']==fold],
        training=[r for r in training if r['held_out_fold']==fold],
        rules=dict(fold=fold,cart_rules=rule['cart_rules'],surrogate_rules=rule['surrogate_rules'])))
target = OUT/'fixtures/archived_record_fixture.json'
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(snapshot,separators=(',',':'))+'\n')
print('Created archived-data test fixture (not a new model run):',target)
