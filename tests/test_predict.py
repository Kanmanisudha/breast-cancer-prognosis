import json
from io import StringIO
from pathlib import Path

import numpy as np
import pytest

from prognosis.predict import Predictor, read_expression_csv, validate

MANIFEST = {'expression_scale': 'scale', 'age_range': [20, 90],
            'sex_values': ['FEMALE', 'MALE'], 'stage_values': ['I', 'II'],
            'required_genes': ['A', 'B']}


def payload():
    return {'clinical': {'age_years': 50, 'sex': 'female', 'stage': 'II'},
            'expression_scale': 'scale', 'expression': {'A': 1., 'B': 2.}}


def test_valid_input():
    c, e = validate(payload(), MANIFEST)
    assert c.sex.iloc[0] == 'FEMALE'
    assert list(e.columns) == ['A', 'B']


@pytest.mark.parametrize('change', [
    lambda p: p.update(expression_scale='raw'),
    lambda p: p['clinical'].update(age_years=100),
    lambda p: p['clinical'].update(stage='V'),
    lambda p: p['expression'].pop('A'),
    lambda p: p['expression'].update(A=float('nan')),
])
def test_invalid_input(change):
    p = payload()
    change(p)
    with pytest.raises(ValueError):
        validate(p, MANIFEST)


def test_csv_validation():
    assert read_expression_csv(StringIO('gene_id,expression\nA,1.5\nB,2\n')) == {'A': 1.5, 'B': 2.}
    with pytest.raises(ValueError):
        read_expression_csv(StringIO('gene_id,expression\nA,1\nA,2\n'))


def test_packaged_prediction():
    directory = Path('models/deployment/v1')
    if not directory.exists():
        pytest.skip('Packaged model is not present')
    example = json.loads((directory / 'synthetic_example.json').read_text(encoding='utf-8'))
    result = Predictor(directory).predict(example)
    curve = np.array([p['pfi_free_probability'] for p in result['curve']])
    assert np.isfinite(curve).all()
    assert ((0 <= curve) & (curve <= 1)).all()
    assert (np.diff(curve) <= 1e-10).all()
    assert len(result['horizons']) == 2
    expression = read_expression_csv(directory / 'synthetic_expression.csv')
    assert set(expression) == set(example['expression'])
    assert all(abs(expression[g] - example['expression'][g]) < 1e-8 for g in expression)
