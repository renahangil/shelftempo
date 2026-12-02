"""Check that the baseline entry point renders without a database."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_baseline_renders():
    entrypoint = Path(__file__).resolve().parents[2] / "streamlit_app.py"
    app = AppTest.from_file(str(entrypoint)).run()

    assert not app.exception
    assert [title.value for title in app.title] == ["ShelfTempo"]
    assert [block.value for block in app.markdown] == [
        "Inventory replenishment policy simulator."
    ]
    assert "This preview is running." in app.info[0].value
