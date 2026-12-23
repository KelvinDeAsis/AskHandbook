"""Fixtures shared by the tests."""

import json

import numpy as np
import pytest
from fakes import CHUNKS, EXAMPLES, VECTORS

from app.index import save_index


@pytest.fixture
def index_path(tmp_path):
    """The made-up index, with the made-up examples next to it."""
    path = tmp_path / "index.json"
    save_index(path, "fake-hash", "fake-embedding", CHUNKS, np.array(VECTORS))
    path.with_name("examples.json").write_text(json.dumps(EXAMPLES), encoding="utf-8")
    return path
