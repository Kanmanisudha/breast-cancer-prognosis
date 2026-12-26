import numpy as np
import pandas as pd
import pytest

from prognosis.evaluate import brier_terms, calibration, censor_survival


def test_brier_without_censoring():
    train = pd.DataFrame({'pfi_days': [1., 2., 4., 5.], 'pfi_event': [1, 1, 1, 1]})
    test = pd.DataFrame({'pfi_days': [1., 4.], 'pfi_event': [1, 1]})
    terms = brier_terms(test, np.array([0.2, 0.7]), 2., censor_survival(train))
    assert terms == pytest.approx([0.04, 0.09])


def test_censored_before_horizon_has_zero_contribution():
    train = pd.DataFrame({'pfi_days': [1., 2., 4., 5.], 'pfi_event': [1, 0, 1, 1]})
    test = pd.DataFrame({'pfi_days': [1., 4.], 'pfi_event': [0, 1]})
    terms = brier_terms(test, np.array([0.2, 0.7]), 2., censor_survival(train))
    assert terms[0] == 0
    assert terms[1] > 0


def test_sparse_calibration_suppressed():
    test = pd.DataFrame({'pfi_days': [1., 4., 5.], 'pfi_event': [1, 0, 1]})
    groups = calibration(test, np.array([0.8, 0.4, 0.2]), 2.)
    assert all(g['observed_risk'] is None for g in groups)
