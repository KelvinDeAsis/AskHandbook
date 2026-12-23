"""Tests for the build script and the real Gemini clients. Nothing leaves this machine."""

import socket
import time

import pytest

from app import models
from app.config import Settings
from scripts import build_index


def test_build_refuses_another_pdf(tmp_path, monkeypatch):
    pdf = tmp_path / "other.pdf"
    pdf.write_bytes(b"%PDF not the handbook")
    monkeypatch.setattr("sys.argv", ["build_index", str(pdf), "--dry-run"])
    with pytest.raises(SystemExit, match="not the handbook"):
        build_index.main()


def test_search_gives_up_when_the_service_hangs(monkeypatch):
    with socket.create_server(("127.0.0.1", 0)) as server:  # accepts, but never replies
        port = server.getsockname()[1]
        monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{port}")
        monkeypatch.setattr(models, "SEARCH_TIMEOUT_SECONDS", 1)
        embeddings = models.make_embeddings(Settings(gemini_api_key="fake"))
        start = time.monotonic()
        with pytest.raises(Exception, match="timed out"):
            embeddings.embed_query("When is tea?")
        assert 0.5 < time.monotonic() - start < 5
