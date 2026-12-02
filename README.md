# ShelfTempo

ShelfTempo is an inventory replenishment policy simulator in development.
The current preview starts without database credentials.

## Run the preview locally

From the repository root, with Python 3.13 and uv installed:

```text
uv venv --python 3.13 .venv
uv pip install -r requirements.txt
uv run --no-sync streamlit run streamlit_app.py
```

See [the project summary](PROJECT_SUMMARY.md) for the verified foundation and
remaining work. See [the accessibility plan](ACCESSIBILITY.md) for the
keyboard, screen-reader, and contrast checks planned for the simulator.
