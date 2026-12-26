"""Fit fixed-penalty models on a stratified training partition."""
import argparse
import gzip
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lifelines.utils import concordance_index

from .modeling import fit_model, patient_split


def load_data(directory):
    clinical = pd.read_csv(directory / 'clinical.tsv', sep='\t')
    path = directory / 'expression.tsv.gz'
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        columns = stream.readline().rstrip('\r\n').split('\t')
    types = dict.fromkeys(columns[1:], np.float32)
    types[columns[0]] = str
    expression = pd.read_csv(path, sep='\t', index_col=0, dtype=types)
    if not clinical.patient_id.is_unique or not expression.index.is_unique:
        raise ValueError('Duplicate patient IDs')
    if set(clinical.patient_id) != set(expression.index):
        raise ValueError('Clinical and expression patients differ')
    if not clinical.pfi_event.isin([0, 1]).all() or not (clinical.pfi_days > 0).all():
        raise ValueError('Invalid survival outcomes')
    expression = expression.loc[clinical.patient_id].reset_index(drop=True)
    return clinical, expression


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--output', type=Path, default=Path('models/phase2'))
    args = parser.parse_args()
    clinical, expression = load_data(args.data)
    train, test = patient_split(clinical)
    args.output.mkdir(parents=True, exist_ok=True)
    split = pd.DataFrame({'patient_id': clinical.patient_id, 'partition': 'test'})
    split.loc[train, 'partition'] = 'train'
    split.to_csv(args.output / 'split.tsv', sep='\t', index=False)
    c = clinical.iloc[train].reset_index(drop=True)
    e = expression.iloc[train].reset_index(drop=True)
    summary = {'seed': 42, 'train_patients': len(train), 'test_patients': len(test),
               'train_events': int(c.pfi_event.sum()),
               'test_events': int(clinical.iloc[test].pfi_event.sum()),
               'endpoint': 'TCGA-CDR PFI, days', 'penalizer': 0.1,
               'l1_ratio': 0.5, 'gene_selection': 'top 100 training variance',
               'models': {}}
    for mode in ['clinical', 'gene', 'combined']:
        print(f'Training {mode}', flush=True)
        bundle = fit_model(mode, c, e)
        x = bundle['features'].transform(c, e)
        hazard = bundle['model'].predict_partial_hazard(x).to_numpy()
        score = concordance_index(c.pfi_days, -hazard, c.pfi_event)
        summary['models'][mode] = {'training_concordance': float(score),
                                   'features': x.shape[1]}
        joblib.dump(bundle, args.output / f'{mode}.joblib', compress=3)
    (args.output / 'training_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
