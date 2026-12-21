# Contributing

Use a Task branch from current `main` and include the Jira key in the branch or
PR. Open a PR for every change to `main`, including root README edits. Keep
repository material in English and link the relevant verification evidence.
See [AGENTS.md](AGENTS.md) for the project workflow.

Install and verify from the repository root with Python 3.13 and uv:

```text
uv venv --python 3.13 .venv
uv pip install -r requirements.txt
uv pip install -r requirements-ci.txt
uv run --no-sync ruff check streamlit_app.py src scripts tests migrations
uv run --no-sync ruff format --check streamlit_app.py src scripts tests migrations
docker compose pull
docker pull duckdb/duckdb:1.5.6
uv run --no-sync python -m pytest -q tests
```

The PostgreSQL integration test owns and removes a disposable Compose
project. See the [local database runbook](docs/operations/local-databases.md)
and the [migration guide](migrations/README.md).

For pull requests targeting `main`, review the `validation` and `browser`
jobs before approving the merge. The browser job runs Chromium against
Streamlit with synthetic sales and checks the desktop comparison in English,
Portuguese, and Spanish. Pull requests targeting `staging`, pushes to `main`
or `staging`, and manual browser runs also exercise the mobile viewport. The
browser job uploads screenshots for the viewports it exercises.

The PR workflows skip Markdown-only changes. Push workflows skip root
README-only changes. The public production smoke test is a separate manual
workflow to run after an approved promotion.
