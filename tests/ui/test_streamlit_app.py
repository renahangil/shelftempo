"""Check the preview and historical sales selection through Streamlit."""

from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from shelftempo import serving


ENTRYPOINT = Path(__file__).resolve().parents[2] / "streamlit_app.py"


def test_baseline_renders(monkeypatch):
    monkeypatch.delenv("SHELFTEMPO_LOCAL_SERVING", raising=False)
    app = AppTest.from_file(str(ENTRYPOINT)).run()

    assert not app.exception
    assert [title.value for title in app.title] == ["ShelfTempo"]
    assert [block.value for block in app.markdown] == [
        "Inventory replenishment policy simulator."
    ]
    assert "This preview is running." in app.info[0].value


def test_sales_selection_preserves_zero_and_signals_unavailable_days(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")
    queries = []

    def read_json(query, **values):
        if query == serving.CATALOG:
            return {
                "version": "fixture",
                "products": [["A", "Product A", "2026-01-01", "2026-01-05"]],
            }
        assert query == serving.WINDOW
        queries.append(values)
        return [
            ["2026-01-02", 0, True],
            ["2026-01-03", 8, False],
            ["2026-01-05", 3, True],
        ]

    monkeypatch.setattr(serving, "_read_json", read_json)
    app = AppTest.from_file(str(ENTRYPOINT)).run()
    assert not app.exception
    assert app.selectbox[0].label == "SKU"
    assert not queries
    app.selectbox[0].set_value("A").run()
    app.date_input[0].set_value((date(2026, 1, 2), date(2026, 1, 5))).run()

    assert not app.exception
    assert app.caption[0].value == "Dataset version: fixture"
    assert queries[-1] == {
        "release_version": "fixture",
        "stock_code": "A",
        "first_day": date(2026, 1, 2),
        "last_day": date(2026, 1, 5),
    }
    assert app.warning[0].value == "Sales data is unavailable for 2 of 4 days."
    assert app.table[0].value["Eligible sales (units)"].tolist() == [
        "0",
        "Unavailable",
        "Unavailable",
        "3",
    ]


def test_no_active_release(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")
    monkeypatch.setattr(serving, "_read_json", lambda *_: None)
    app = AppTest.from_file(str(ENTRYPOINT)).run()

    assert not app.exception
    assert app.info[0].value == "No validated dataset release is active."
    assert not app.selectbox


def test_database_unavailable(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")

    def fail(*args, **kwargs):
        raise FileNotFoundError("private Docker diagnostic")

    monkeypatch.setattr(serving.subprocess, "run", fail)
    app = AppTest.from_file(str(ENTRYPOINT)).run()

    assert not app.exception
    assert "local sales database is unavailable" in app.error[0].value
