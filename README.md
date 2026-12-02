# ShelfTempo

ShelfTempo is an inventory replenishment policy simulator in development.
The current preview starts without database credentials.

The simulator will answer when changing the replenishment policy improves
service or reduces inventory. For example, two policies can be replayed on
the same SKU history to compare stockouts and average stock.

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

## Data and license

The planned data source is [Online Retail II](docs/data-attribution.md) by
Daqing Chen, distributed by the UCI Machine Learning Repository under CC BY
4.0. ShelfTempo software is licensed under [GPL-3.0-only](LICENSE).

See [Contributing](CONTRIBUTING.md) and the
[local database runbook](docs/operations/local-databases.md) for development.
