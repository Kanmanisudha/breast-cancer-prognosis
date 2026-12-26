from pathlib import Path

import pytest

pytest.importorskip('streamlit')
pytest.importorskip('plotly')
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / 'app.py'


def test_synthetic_dashboard_prediction():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    assert len(app.metric) == 2
    assert '3-year' in app.metric[0].label
    assert '5-year' in app.metric[1].label


def test_upload_requires_file_and_scale_confirmation():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    app.radio[0].set_value('Upload CSV').run()
    app.button[0].click().run()
    assert not app.exception
    assert len(app.error) == 1
    assert len(app.metric) == 0
