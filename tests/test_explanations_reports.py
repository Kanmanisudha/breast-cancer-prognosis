import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip('reportlab')
from prognosis.predict import Predictor
from prognosis.report import make_report


def test_explanation_and_report():
    package = Path('models/deployment/v1')
    if not package.exists():
        pytest.skip('Packaged model is not present')
    payload = json.loads((package / 'synthetic_example.json').read_text(encoding='utf-8'))
    result = Predictor(package).predict(payload)
    explanation = result['explanation']
    total = sum(f['contribution'] for f in explanation['factors']) + explanation['other_contribution']
    assert np.isclose(total, explanation['log_relative_hazard'])
    assert len(explanation['factors']) == 6
    report = make_report(result, payload['clinical'], generated=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert report.startswith(b'%PDF-')
    assert b'%%EOF' in report[-20:]
