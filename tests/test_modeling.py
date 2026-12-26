import numpy as np
import pandas as pd
import pytest

from prognosis.modeling import Features, patient_split


def example():
    c = pd.DataFrame({'age_years': [40, 50, 60, 70, 80, 55, 65, 45, 52, 62],
                      'sex': ['FEMALE'] * 9 + ['MALE'],
                      'stage': ['I', 'II'] * 5,
                      'pfi_event': [0, 1] * 5})
    e = pd.DataFrame({'A': np.arange(10), 'B': np.ones(10), 'C': np.arange(10) * 3})
    return c, e


def test_split_disjoint_and_stratified():
    c, _ = example()
    train, test = patient_split(c)
    assert not set(train) & set(test)
    assert c.iloc[test].pfi_event.sum() == 1


def test_features_fit_training_only_and_drop_constants():
    c, e = example()
    features = Features('combined', 1).fit(c.iloc[:8], e.iloc[:8])
    assert features.genes == ['C']
    assert 'sex_MALE' not in features.columns
    x = features.transform(c.iloc[8:], e.iloc[8:])
    assert list(x.columns) == features.columns
    with pytest.raises(ValueError, match='Missing'):
        features.transform(c.iloc[8:], e.iloc[8:].drop(columns='C'))
