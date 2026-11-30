"""The dashboard renders without raising, with or without a live API.

Uses Streamlit's own headless test harness, so it needs no browser and no
server. API failures are expectations, not errors: the app is written to show a
warning instead.
"""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py"


def test_app_renders_without_exceptions():
    app = AppTest.from_file(str(APP), default_timeout=30).run()

    assert not app.exception
    assert app.title[0].value == "Telecom Churn | Hybrid Data Pipeline"
    assert len(app.tabs) == 5


def test_whatif_form_is_present():
    app = AppTest.from_file(str(APP), default_timeout=30).run()

    labels = [widget.label for widget in app.number_input]
    assert "Age" in labels
    assert "Active days (derived)" in labels
