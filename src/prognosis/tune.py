"""Tune fixed Cox penalty candidates without consulting the test partition."""
import argparse
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lifelines.utils import concordance_index
from lifelines.exceptions import ConvergenceWarning
from sklearn.model_selection import StratifiedKFold

from .modeling import fit_model
from .train import load_data

MODES = ('clinical', 'gene', 'combined')
PENALTIES = (0.0001, 0.001, 0.01)


def load_partition(data, split):
    clinical, expression = load_data(data)
    ids = pd.read_csv(split, sep='\t')
    if (not ids.patient_id.is_unique or set(ids.patient_id) != set(clinical.patient_id)
            or not ids.partition.isin(['train', 'test']).all()):
        raise ValueError('Invalid saved patient split')
    partition = clinical.patient_id.map(ids.set_index('patient_id').partition)
    return clinical, expression, partition


def subset(clinical, expression, indices):
    return (clinical.iloc[indices].reset_index(drop=True),
            expression.iloc[indices].reset_index(drop=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--split', type=Path, default=Path('models/phase2/split.tsv'))
    parser.add_argument('--output', type=Path, default=Path('models/phase3_revised'))
    args = parser.parse_args()
    c, e, partition = load_partition(args.data, args.split)
    c, e = subset(c, e, np.flatnonzero(partition.eq('train')))
    args.output.mkdir(parents=True, exist_ok=True)
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
    records = []
    for fold, (train, valid) in enumerate(folds.split(c, c.pfi_event), 1):
        ct, et = subset(c, e, train)
        cv, ev = subset(c, e, valid)
        for mode in MODES:
            for penalty in PENALTIES:
                print(f'Fold {fold}: {mode}, penalty {penalty}', flush=True)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always', ConvergenceWarning)
                    bundle = fit_model(mode, ct, et, penalizer=penalty)
                failed = any('failed to converge' in str(w.message).lower()
                             or 'convergence halted' in str(w.message).lower() for w in caught)
                x = bundle['features'].transform(cv, ev)
                risk = bundle['model'].predict_log_partial_hazard(x).to_numpy()
                if np.std(risk) < 1e-5:
                    risk = np.zeros_like(risk)
                score = concordance_index(cv.pfi_days, -risk, cv.pfi_event)
                records.append({'fold': fold, 'mode': mode, 'penalty': penalty,
                                'concordance': float(score), 'converged': not failed})
    results = pd.DataFrame(records)
    results.to_csv(args.output / 'cross_validation.tsv', sep='\t', index=False)
    valid = results.groupby(['mode', 'penalty']).converged.transform('all')
    means = results.loc[valid].groupby(['mode', 'penalty']).concordance.mean()
    selected = {}
    for mode in MODES:
        candidates = [p for p in PENALTIES if (mode, p) in means.index]
        if not candidates:
            raise RuntimeError(f'No fully converged candidates for {mode}')
        penalty = float(max(candidates, key=lambda p: (means.loc[mode, p], p)))
        selected[mode] = penalty
        print(f'Refitting {mode}: {penalty}', flush=True)
        bundle = fit_model(mode, c, e, penalizer=penalty)
        joblib.dump(bundle, args.output / f'{mode}.joblib', compress=3)
    (args.output / 'selected_penalties.json').write_text(json.dumps(selected, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
