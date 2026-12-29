import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Set before the app is imported, so tests never touch your own database
os.environ["CHROMA_PATH"] = tempfile.mkdtemp()
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app  # noqa: E402
import embed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def sample_docs():
    for path in sorted((ROOT / "backend" / "sample_docs").glob("*.md")):
        embed.ingest_file(str(path), app.collection)


@pytest.fixture
def client():
    return TestClient(app.app)
