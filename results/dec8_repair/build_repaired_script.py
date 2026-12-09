#!/usr/bin/env python3
"""Build a standalone Code Editor script from checked archived references."""
import csv
import hashlib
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


def reference():
    sources = json.loads((OLD/'task_a_validation.json').read_text())['sources']
    refs = {}
    for name, filename in [('archive','archive_predictions_snapshot.csv'),
                           ('predictions','predictions_reference_snapshot.csv'),
                           ('training','training_reference_snapshot.csv')]:
        path = OLD/filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sources[name]['sha256'], filename
        refs[name] = read(path)
    archived = {r['lake_uid']: int(r['rf_class']) for r in refs['archive']}
    cohort = {}
    for row in refs['predictions']:
        if row['study'] != 'base':
            continue
        uid = row['lake_uid']
        assert uid not in cohort
        cohort[uid] = {k: float(row[k]) for k in FEATURES}
        cohort[uid].update({k: row[k] for k in ['basin','era_cell','block_id']})
        cohort[uid].update({k: int(row[k]) for k in ['fold','match_y','rf_original']})
        assert cohort[uid]['rf_original'] == archived[uid]
    assert len(cohort) == 891 and sum(r['match_y'] for r in cohort.values()) == 32
    assert sum(r['rf_original'] for r in cohort.values()) == 62
    train = [r for r in refs['training'] if r['study'] == 'base']
    result = dict(cohort=cohort, training_ids=[], listed_training_ids=[], training_basin_n=[])
    for fold, count in enumerate([68,68,72]):
        rows = [r for r in train if int(r['held_out_fold']) == fold]
        assert len(rows) == len({r['lake_uid'] for r in rows}) == count
        result['training_ids'].append(sorted(r['lake_uid'] for r in rows))
        result['listed_training_ids'].append(sorted(r['lake_uid'] for r in rows if r['match_y']=='1'))
        result['training_basin_n'].append({b: sum(r['basin']==b for r in rows) for b in ['Koshi','Gandaki','Karnali']})
    return result


def main():
    original = (OLD/'ee_base_functions.js').read_text()
    functions = original[original.index('var T ='):]
    assert functions.count('function sample(pool)') == 1
    assert functions.count(".randomColumn('sample_u',SEED,'uniform',['lake_uid'])") == 1
    functions = functions.replace('function sample(pool)', 'function sample(pool,samplingSeed)')
    functions = functions.replace(".randomColumn('sample_u',SEED,'uniform',['lake_uid'])",
                                  ".randomColumn('sample_u',samplingSeed,'uniform',['lake_uid'])")
    ref = reference()
    (OUT/'reference.json').write_text(json.dumps(ref, separators=(',',':'))+'\n')
    code = '// December 8 validation/transport repair. Original archived files are preserved.\n'
    code += 'var REFERENCE='+json.dumps(ref,separators=(',',':'))+';\n'
    code += functions+'\n'+(OUT/'validate_records.js').read_text()+'\n'
    code += (OUT/'run_seed_variability.js').read_text()
    target = OUT/'dec8_seed_variability_repaired.js'
    target.write_text(code)
    print(json.dumps({'script':str(target),'bytes':target.stat().st_size,
        'sha256':hashlib.sha256(code.encode()).hexdigest()},indent=2))


if __name__ == '__main__':
    main()
