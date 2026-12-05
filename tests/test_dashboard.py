"""Smoke-tests the Streamlit app headlessly. Skipped when streamlit is not installed
(core requirements.txt stays minimal; install requirements-dashboard.txt to run these)."""
import pytest
pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from pathlib import Path
APP = str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py")


def test_app_renders_default_inputs_without_exception():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    labels = [m.label for m in at.metric]
    assert "Clean price" in labels and "Modified duration" in labels


def test_app_price_mode_and_invalid_input():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.radio[0].set_value("Clean price").run()
    assert not at.exception
    at.number_input[1].set_value(0.01).run()              # price too low -> graceful error, no crash
    assert not at.exception
