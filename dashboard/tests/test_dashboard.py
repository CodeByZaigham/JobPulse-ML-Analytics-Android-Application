"""Every page must render, and headline numbers must match the saved results."""
import json
from pathlib import Path

import pytest

pytest.importorskip("streamlit", reason="Dashboard dependencies are installed separately")
pytest.importorskip("plotly")
from streamlit.testing.v1 import AppTest  # noqa: E402

DASHBOARD = Path(__file__).resolve().parents[1]
ROOT = DASHBOARD.parent
PAGES = sorted(path.name for path in (DASHBOARD / "views").glob("*.py"))


def open_page(name):
    app = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=180).run()
    if name != "overview.py":
        app.switch_page(f"views/{name}").run()
    return app


def metric(app, label):
    return next(item.value for item in app.metric if item.label == label)


@pytest.mark.parametrize("name", PAGES)
def test_page_renders(name):
    app = open_page(name)
    assert not app.exception, [item.value for item in app.exception]
    assert not app.error, [item.value for item in app.error]
    assert app.title


def test_overview_matches_cleaning_report():
    totals = json.loads((ROOT / "reports/cleaning/cleaning_summary.json").read_text())
    app = open_page("overview.py")
    assert metric(app, "Raw rows") == f"{totals['rows_in']:,}"
    assert metric(app, "Postings kept") == f"{totals['rows_out']:,}"
    assert metric(app, "Test MAE") == "79.95"


def test_salary_rule_is_applied_to_typed_input():
    app = open_page("cleaning.py")
    next(button for button in app.button if button.label == "Clean this posting").click().run()
    assert not app.exception
    result = app.dataframe[-1].value.set_index("Field")["After cleaning"]
    assert result["job_title"] == "line cook"
    assert result["province"] == "Québec"
    assert result["salary_per"] == "hour"
    assert result["weekly_hours_max"] == "35.00"


def test_pipeline_runs_on_the_made_up_sample():
    app = open_page("pipeline.py")
    app.segmented_control[0].set_value("Made-up sample").run()
    next(button for button in app.button if button.label == "Run pipeline").click().run()
    assert not app.exception, [item.value for item in app.exception]
    assert not app.error, [item.value for item in app.error]
    assert metric(app, "Rows in") == "6,000"
    app.toggle[-1].set_value(True).run()
    assert not app.exception, [item.value for item in app.exception]


def test_published_models_match_saved_forecasts():
    torch = pytest.importorskip("torch")
    expected = json.loads((ROOT / "models/ensemble/metadata.json").read_text())["torch"]
    if str(torch.__version__) != expected:
        pytest.skip(f"Published models need PyTorch {expected}")
    app = open_page("live.py")
    assert not app.error
    assert any("match the saved values" in item.value for item in app.success)
