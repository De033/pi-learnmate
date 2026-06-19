"""Shared test fixtures — each test function gets a clean DB."""
import os
import tempfile

import pytest


@pytest.fixture(autouse=True)
def isolate_db():
    """Fresh temp DB for every test function."""
    tmpdir = tempfile.mkdtemp()
    os.environ["LEARNMATE_DATA"] = tmpdir
    # Force store to disconnect from any previous DB
    import store
    if store._conn is not None:
        try:
            store._conn.close()
        except Exception:
            pass
    store._conn = None
    yield
    # Cleanup
    if store._conn is not None:
        try:
            store._conn.close()
        except Exception:
            pass
    store._conn = None
