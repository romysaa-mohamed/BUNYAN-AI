"""Every test run uses a throwaway database and data folder."""
import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="bunyan_test_")
os.environ["BUNYAN_DATA_DIR"] = _tmp
os.environ["BUNYAN_DB_URL"] = f"sqlite:///{_tmp}/test.db"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

from database.seed import seed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded():
    seed()
