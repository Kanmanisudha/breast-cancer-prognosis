"""Package the tuned combined model and its prediction contract."""
import argparse
import csv
import json
import platform
import shutil
from importlib.metadata import version
from pathlib import Path

import joblib
import pandas as pd
from lifelines import KaplanMeierFitter

SCALE = 'xena_hiseqv2_log2_rsem_normalized_count_plus_1'
LIBRARIES = ('numpy', 'pandas', 'scipy', 'scikit-learn', 'lifelines', 'joblib')


def build(data, split, models, destination):
    if destination.exists():
        raise FileExistsError(f'Package already exists: {destination}')
    clinical = pd.read_csv(data / 'clinical.tsv', sep='\t')
    partitions = pd.read_csv(split, sep='\t').set_index('patient_id').partition
    if not partitions.index.is_unique or set(partitions.index) != set(clinical.patient_id):
        raise ValueError('Split does not match clinical patients')
    train = clinical.loc[clinical.patient_id.map(partitions).eq('train')]
    censor = KaplanMeierFitter().fit(train.pfi_days, 1 - train.pfi_event)
    horizons = [h for h in (1095.75, 1826.25) if (train.pfi_days >= h).sum() >= 20
                and float(censor.predict(h)) >= 0.1]
    if not horizons:
        raise ValueError('No supported prediction horizons')
    bundle = joblib.load(models / 'combined.joblib')
    features = bundle['features']
    if features.mode != 'combined':
        raise ValueError('Expected combined model')
    metadata = {
        'package_version': '0.4.0', 'model': 'elastic-net Cox, combined',
        'endpoint': 'TCGA-CDR progression-free interval', 'time_unit': 'days',
        'status': 'Prototype for demonstration. Not clinically validated.',
        'expression_scale': SCALE, 'required_genes': list(features.genes),
        'clinical_fields': ['age_years', 'sex', 'stage'],
        'age_range': [float(train.age_years.min()), float(train.age_years.max())],
        'sex_values': sorted(train.sex.dropna().str.upper().unique().tolist()),
        'stage_values': sorted(train.stage.fillna('UNKNOWN').str.upper().unique().tolist()),
        'horizons_days': horizons, 'curve_max_days': max(horizons),
        'training_patients': len(train), 'training_events': int(train.pfi_event.sum()),
        'evaluation_note': 'Phase 3 evaluation is exploratory. See PHASE3.md.',
        'python': platform.python_version(), 'libraries': {p: version(p) for p in LIBRARIES},
    }
    destination.mkdir(parents=True)
    shutil.copy2(models / 'combined.joblib', destination / 'combined.joblib')
    (destination / 'manifest.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    example = {'clinical': {'age_years': float(train.age_years.median()),
                             'sex': 'FEMALE', 'stage': 'II'},
               'expression_scale': SCALE,
               'expression': {str(g): float(features.gene_medians[g]) for g in features.genes}}
    (destination / 'synthetic_example.json').write_text(json.dumps(example, indent=2), encoding='utf-8')
    with (destination / 'synthetic_expression.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['gene_id', 'expression'])
        writer.writerows(example['expression'].items())
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--split', type=Path, default=Path('models/phase2/split.tsv'))
    parser.add_argument('--models', type=Path, default=Path('models/phase3_revised'))
    parser.add_argument('--output', type=Path, default=Path('models/deployment/v1'))
    args = parser.parse_args()
    manifest = build(args.data, args.split, args.models, args.output)
    print(f"Packaged {len(manifest['required_genes'])} genes in {args.output}")


if __name__ == '__main__':
    main()
