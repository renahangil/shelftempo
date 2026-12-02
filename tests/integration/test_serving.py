"""Exercise the Alembic and synthetic serving-load checks in disposable Docker."""

import subprocess
import sys
from pathlib import Path


def test_serving_migration_and_repeat_load():
    root = Path(__file__).resolve().parents[2]
    subprocess.run(
        [sys.executable, str(root / "scripts" / "validate_serving_migration.py")],
        cwd=root,
        check=True,
        timeout=180,
    )
