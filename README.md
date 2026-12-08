![ShelfTempo — Inventory replenishment simulator](assets/brand/readme-banner.png)

**[Open the simulator](https://shelftempo.streamlit.app/)**

Compare two replenishment policies on the same sales history. Choose a product and period, set shared assumptions, and compare service, average stock and simulated cost. Historical sales approximate demand. The application opens in English and also offers Brazilian Portuguese and Spanish. Product descriptions retain their original language.

## Run the preview locally

From the repository root, with Python 3.13 and uv installed:

```text
uv venv --python 3.13 .venv
uv pip install -r requirements.txt
uv run --no-sync streamlit run streamlit_app.py
```

To browse historical sales from the validated release in the existing local
serving container, run the preview on loopback from PowerShell:

```powershell
$env:SHELFTEMPO_LOCAL_SERVING = '1'
uv run --no-sync streamlit run streamlit_app.py --server.address 127.0.0.1
```

This mode uses Docker Desktop and the local `shelftempo-serving` container
described in the [local database runbook](docs/operations/local-databases.md).
Select a SKU and an inclusive range of up to 366 days. The sales table shows
eligible units, including covered zeros, and marks unavailable dates explicitly.
Choose a fully covered range, adjust the shared and policy-specific inputs,
and select **Run comparison**. Use **Results view** to choose **Chart and table**
or **Table only**. Both options include the policy summary and daily inventory
table.

For a local staging rehearsal, supply `SHELFTEMPO_DATABASE_URL` through the
environment's secret mechanism. Use the pooled PostgreSQL URL for the staging
reader and launch the app on loopback with the same Streamlit command. When
configured, this URL selects the remote source. The app verifies the TLS
certificate and hostname, requires channel binding, and reads in read-only
transactions. Keep the URL out of source control and command history.

See [the project summary](PROJECT_SUMMARY.md) for the verified foundation and
remaining work. See [the accessibility plan](ACCESSIBILITY.md) for the
keyboard, screen-reader, and contrast checks planned for the simulator.

## Data and license

The planned data source is [Online Retail II](docs/data-attribution.md) by
Daqing Chen, distributed by the UCI Machine Learning Repository under CC BY
4.0. ShelfTempo software is licensed under [GPL-3.0-only](LICENSE).

See [Contributing](CONTRIBUTING.md) and the
[local database runbook](docs/operations/local-databases.md) for development.
