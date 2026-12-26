"""Local prediction contract for the demonstration dashboard."""
import argparse
import json
import warnings
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .explain import explain_prediction


def read_expression_csv(stream):
    """Read a single-sample CSV with gene_id and expression columns."""
    frame = pd.read_csv(stream, dtype={'gene_id': str})
    if not {'gene_id', 'expression'}.issubset(frame.columns):
        raise ValueError('CSV requires gene_id and expression columns')
    if frame.gene_id.isna().any() or not frame.gene_id.is_unique:
        raise ValueError('Gene IDs must be present and unique')
    values = pd.to_numeric(frame.expression, errors='coerce')
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError('Expression values must be finite numbers')
    return dict(zip(frame.gene_id, values.astype(float)))


def validate(payload, manifest):
    if not isinstance(payload, dict) or payload.get('expression_scale') != manifest['expression_scale']:
        raise ValueError('Declare the required expression scale from the model manifest')
    clinical = payload.get('clinical')
    expression = payload.get('expression')
    if not isinstance(clinical, dict) or not isinstance(expression, dict):
        raise ValueError('Clinical and expression objects are required')
    try:
        age = float(clinical['age_years'])
    except (KeyError, TypeError, ValueError):
        raise ValueError('A numeric age is required') from None
    low, high = manifest['age_range']
    if not np.isfinite(age) or not low <= age <= high:
        raise ValueError(f'Age must be within the training range {low:g}–{high:g}')
    sex = str(clinical.get('sex', '')).upper()
    stage = str(clinical.get('stage', '')).upper()
    if sex not in manifest['sex_values'] or stage not in manifest['stage_values']:
        raise ValueError('Sex or stage is outside the supported categories')
    genes = manifest['required_genes']
    missing = [g for g in genes if g not in expression]
    if missing:
        raise ValueError(f'{len(missing)} required genes are missing')
    try:
        values = np.array([float(expression[g]) for g in genes])
    except (TypeError, ValueError):
        raise ValueError('Gene values must be numeric') from None
    if not np.isfinite(values).all():
        raise ValueError('Gene values must be finite')
    c = pd.DataFrame([{'age_years': age, 'sex': sex, 'stage': stage}])
    e = pd.DataFrame([values], columns=genes)
    return c, e


class Predictor:
    def __init__(self, directory):
        directory = Path(directory)
        self.manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
        mismatches = []
        for name, expected in self.manifest['libraries'].items():
            try:
                actual = version(name)
            except PackageNotFoundError:
                actual = 'missing'
            if actual != expected:
                mismatches.append(f'{name} {actual} (trained with {expected})')
        if mismatches:
            warnings.warn('Model environment differs: ' + ', '.join(mismatches), RuntimeWarning)
        self.bundle = joblib.load(directory / 'combined.joblib')
        features = self.bundle['features']
        if features.mode != 'combined' or list(features.genes) != self.manifest['required_genes']:
            raise ValueError('Model and manifest gene schema differ')

    def predict(self, payload):
        clinical, expression = validate(payload, self.manifest)
        x = self.bundle['features'].transform(clinical, expression)
        horizons = self.manifest['horizons_days']
        maximum = self.manifest['curve_max_days']
        times = sorted(set([*np.arange(30., maximum, 30.).tolist(), *horizons]))
        survival = self.bundle['model'].predict_survival_function(x, times=times).iloc[:, 0].to_numpy()
        if not np.isfinite(survival).all():
            raise ValueError('Model produced a non-finite prediction')
        lookup = dict(zip(times, survival))
        scaled_genes = x[[c for c in x if c.startswith('gene_')]].to_numpy()
        extreme = int((np.abs(scaled_genes) > 5).sum())
        return {'status': self.manifest['status'], 'package_version': self.manifest['package_version'],
                'endpoint': self.manifest['endpoint'],
                'explanation': explain_prediction(self.bundle['model'], x),
                'quality_notes': ([f'{extreme} selected genes are over 5 training standard deviations from the mean.']
                                  if extreme else []),
                'horizons': [{'days': h, 'pfi_event_risk': float(1 - lookup[h]),
                              'pfi_free_probability': float(lookup[h])} for h in horizons],
                'curve': [{'days': 0., 'pfi_free_probability': 1.}] +
                         [{'days': t, 'pfi_free_probability': float(s)} for t, s in zip(times, survival)]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, default=Path('models/deployment/v1'))
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding='utf-8-sig'))
    print(json.dumps(Predictor(args.package).predict(payload), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
