"""Check the preview and historical sales selection through Streamlit."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from shelftempo import serving


ENTRYPOINT = Path(__file__).resolve().parents[2] / "streamlit_app.py"


@pytest.fixture(autouse=True)
def clear_remote_serving(monkeypatch):
    monkeypatch.delenv(serving.DATABASE_URL_ENV, raising=False)


def test_baseline_renders(monkeypatch):
    monkeypatch.delenv("SHELFTEMPO_LOCAL_SERVING", raising=False)
    app = AppTest.from_file(str(ENTRYPOINT)).run()

    assert not app.exception
    assert app.selectbox(key="language").value == "English"
    assert "Compare how two ordering rules" in app.markdown[0].value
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
    assert app.selectbox[1].label == "SKU"
    assert not queries
    app.selectbox[1].set_value("A").run()
    app.date_input[0].set_value((date(2026, 1, 2), date(2026, 1, 5))).run()

    assert not app.exception
    assert app.caption[1].value == "Dataset version: fixture"
    assert queries[-1] == {
        "release_version": "fixture",
        "stock_code": "A",
        "first_day": date(2026, 1, 2),
        "last_day": date(2026, 1, 5),
    }
    assert app.warning[0].value == "Sales data is unavailable for 2 of 4 days."
    assert not app.button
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
    assert len(app.selectbox) == 1


def test_database_unavailable(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")

    def fail(*args, **kwargs):
        raise FileNotFoundError("private Docker diagnostic")

    monkeypatch.setattr(serving.subprocess, "run", fail)
    app = AppTest.from_file(str(ENTRYPOINT)).run()

    assert not app.exception
    assert "local sales database is unavailable" in app.error[0].value


def test_remote_window_uses_bound_parameters_and_read_only_tls(monkeypatch):
    url = "postgresql://reader@staging-pooler.example.invalid/shelftempo"
    monkeypatch.setenv(serving.DATABASE_URL_ENV, url)
    connection = MagicMock()
    connect = MagicMock()
    connect.return_value.__enter__.return_value = connection
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = ([["2026-01-02", 0, True]],)
    monkeypatch.setattr(serving.psycopg, "connect", connect)

    first, last = date(2026, 1, 2), date(2026, 1, 3)
    code = "quote' and %"
    assert serving.load_window("fixture", code, first, last) == (
        serving.SalesDay(first, 0),
        serving.SalesDay(last, None),
    )
    assert connection.read_only is True
    connect.assert_called_once_with(
        url,
        connect_timeout=5,
        sslmode="verify-full",
        sslrootcert=serving.certifi.where(),
        channel_binding="require",
    )
    query, values = cursor.execute.call_args.args
    assert "%(stock_code)s" in query
    assert code not in query
    assert values == {
        "release_version": "fixture",
        "stock_code": code,
        "first_day": first,
        "last_day": last,
    }


def test_remote_catalog_is_cached_across_app_sessions(monkeypatch):
    monkeypatch.setenv(serving.DATABASE_URL_ENV, "postgresql://fixture")
    calls = []

    def read_catalog(statement, **values):
        assert statement == serving.CATALOG
        calls.append(statement)
        return {
            "version": "cache-fixture",
            "products": [
                ["A", "Product A", "2026-01-01", "2026-01-05"],
            ],
        }

    monkeypatch.setattr(serving, "_read_json", read_catalog)
    st.cache_data.clear()
    try:
        for _ in range(2):
            app = AppTest.from_file(str(ENTRYPOINT)).run()
            assert not app.exception
            assert not app.error
            assert app.selectbox[1].options == ["A · Product A"]
        assert len(calls) == 1
    finally:
        st.cache_data.clear()


def test_remote_database_failure_is_sanitized(monkeypatch):
    monkeypatch.setenv(serving.DATABASE_URL_ENV, "postgresql://fixture")
    monkeypatch.delenv("SHELFTEMPO_LOCAL_SERVING", raising=False)
    connect = MagicMock(side_effect=serving.psycopg.OperationalError("private detail"))
    monkeypatch.setattr(serving.psycopg, "connect", connect)

    app = AppTest.from_file(str(ENTRYPOINT)).run()

    connect.assert_called_once()
    assert not app.exception
    assert app.error[0].value == "The sales database is unavailable. Try again shortly."


def test_comparison_controls_and_result_views(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")
    first, last = date(2026, 1, 1), date(2026, 1, 2)

    def read_json(query, **values):
        if query == serving.CATALOG:
            return {
                "version": "fixture",
                "products": [["A", "Product A", first.isoformat(), last.isoformat()]],
            }
        return [[first.isoformat(), 4, True], [last.isoformat(), 6, True]]

    monkeypatch.setattr(serving, "_read_json", read_json)
    app = AppTest.from_file(str(ENTRYPOINT)).run()
    app.selectbox[1].set_value("A").run()
    assert len(app.table) == 1

    app.number_input(key="lead_time").set_value(1).run()
    app.selectbox(key="language").set_value("Português (Brasil)").run()
    assert app.number_input(key="lead_time").value == 1
    assert app.selectbox[1].value == "A"
    assert app.button[0].label == "Comparar políticas"
    app.button[0].click().run()
    assert not app.exception
    assert app.table[1].value["Custo simulado (unidades monetárias)"].tolist() == [
        "7,25",
        "7,00",
    ]
    app.selectbox(key="language").set_value("Español").run()
    assert not app.exception
    assert app.table[1].value["Costo simulado (unidades monetarias)"].tolist() == [
        "7,25",
        "7,00",
    ]
    assert app.selectbox[1].options == ["A · Product A"]
    app.selectbox(key="language").set_value("English").run()
    assert not app.exception
    assert app.table[1].value["Unit fill rate"].tolist() == ["100.00%", "100.00%"]
    assert app.table[1].value["Modeled cost (currency units)"].tolist() == [
        "7.25",
        "7.00",
    ]
    timeline = app.table[2].value
    chart = json.loads(app.get("plotly_chart")[0].proto.spec)["data"]
    for trace in chart:
        assert trace["x"] == timeline["Date"].tolist()
        assert trace["y"] == timeline[f"{trace['name']} (units)"].tolist()
    assert [trace["line"]["dash"] for trace in chart] == ["solid", "dash"]
    assert [trace["y"] for trace in chart] == [[6, 13], [6, 12]]

    app.radio[0].set_value("Table only").run()
    assert not app.get("plotly_chart")
    assert app.table[2].value.equals(timeline)
    app.number_input(key="lead_time").set_value(2)
    app.button[0].click().run()
    assert not app.exception
    assert app.radio[0].value == "Table only"
    assert not app.get("plotly_chart")
    assert app.table[2].value.iloc[-1].tolist() == [last.isoformat(), 0, 0]


def test_zero_demand_displays_unavailable_fill_rates(monkeypatch):
    monkeypatch.setenv("SHELFTEMPO_LOCAL_SERVING", "1")

    def read_json(query, **values):
        if query == serving.CATALOG:
            return {
                "version": "fixture",
                "products": [["A", "Product A", "2026-01-01", "2026-01-01"]],
            }
        return [["2026-01-01", 0, True]]

    monkeypatch.setattr(serving, "_read_json", read_json)
    app = AppTest.from_file(str(ENTRYPOINT)).run()
    app.selectbox[1].set_value("A").run()
    app.button[0].click().run()

    assert not app.exception
    assert app.table[1].value["Unit fill rate"].tolist() == ["N/A", "N/A"]
