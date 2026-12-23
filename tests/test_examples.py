"""Tests for the saved examples: loading them, making them, and the committed file itself."""

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fakes import EXAMPLES, FakeChat, FakeEmbeddings, fake_settings, refusal, reply
from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.config import EXAMPLES_PATH, INDEX_PATH
from app.examples import load_examples
from app.graph import MAX_EXCERPT_LENGTH, MIN_QUOTE_WORDS, find_quote, normalise
from app.main import create_app
from scripts import build_examples

PROJECT = Path(__file__).parent.parent


@pytest.mark.parametrize(("content", "message"), [
    (None, "No saved examples"),
    ("not json", "SavedExamples"),
    ('{"saved_on": "2026-12-24"}', "examples"),
    (json.dumps({**EXAMPLES, "saved_on": "yesterday"}), "saved_on"),
])
def test_app_does_not_start_with_bad_examples(index_path, content, message):
    settings = fake_settings(index_path)
    settings.examples_path.unlink()
    if content is not None:
        settings.examples_path.write_text(content, encoding="utf-8")
    with pytest.raises((RuntimeError, ValueError), match=message):
        with TestClient(create_app(settings, [FakeChat("")], FakeEmbeddings())):
            pass


@pytest.fixture
def build(index_path, monkeypatch):
    """Run the script with fake replies, one per question. Returns the path of its file."""
    settings = fake_settings(index_path)
    pauses = []

    def run(replies):
        monkeypatch.setattr(build_examples, "load_settings", lambda: settings)
        monkeypatch.setattr(build_examples, "make_embeddings", lambda _: FakeEmbeddings())
        monkeypatch.setattr(build_examples, "make_chat_models", lambda _: [FakeChat(replies)])
        monkeypatch.setattr(build_examples.time, "sleep", pauses.append)
        build_examples.main()
        return settings.examples_path

    run.path, run.pauses = settings.examples_path, pauses
    return run


ANSWERS = [reply(text=f"₱{n} ang sagot.", language="Taglish") for n in range(5)]


def test_script_saves_what_the_app_answers(build, capsys):
    path = build([*ANSWERS, refusal("")])
    written = path.read_bytes().decode("utf-8")
    assert "₱0 ang sagot." in written  # readable, not ₱
    assert written.startswith('{\n  "saved_on": ')
    assert written.endswith("}\n") and "\r" not in written

    saved = json.loads(written)
    assert saved["saved_on"] == str(datetime.now(ZoneInfo("Asia/Manila")).date())
    assert [e["question"] for e in saved["examples"]] == [q for q, _ in build_examples.QUESTIONS]
    assert saved["examples"][0]["answer"] == {
        "answered": True, "language": "fil", "text": "₱0 ang sagot.",
        "sources": [{"pages": [{"printed_page": 4, "pdf_page": 14}],
                     "heading": "1. TEA > A. Breaks", "excerpt": "Tea is at three."}],
        "searched_again": False,
    }
    assert load_examples(path).model_dump(mode="json") == saved

    assert build.pauses == [build_examples.SECONDS_BETWEEN_QUESTIONS] * 5
    printed = capsys.readouterr().out
    for example in saved["examples"]:
        assert example["question"] in printed and example["answer"]["text"] in printed


@pytest.mark.parametrize(("replies", "message"), [
    ([ANSWERS[0], RuntimeError("busy")], "13th month pay be given.*RuntimeError"),
    ([ANSWERS[0], refusal("")], "13th month pay be given.*expected an answer"),
    ([*ANSWERS, reply()], "before I resign.*expected a refusal"),
])
def test_script_keeps_the_old_file_when_a_question_goes_wrong(build, replies, message):
    before = build.path.read_bytes()
    with pytest.raises(SystemExit, match=f"(?s){message}") as stopped:
        build(replies)
    assert isinstance(stopped.value.code, str)  # a message, which also means exit code 1
    assert build.path.read_bytes() == before


# The committed file.

@pytest.fixture
def saved():
    return load_examples(PROJECT / EXAMPLES_PATH).examples


def test_committed_examples_match_the_script(saved):
    assert [(e.question, e.answer.answered) for e in saved] == build_examples.QUESTIONS


def test_committed_examples_have_short_sources_unless_refused(saved):
    for example in saved:
        assert bool(example.answer.sources) == example.answer.answered
        for source in example.answer.sources:
            assert 0 < len(source.excerpt) <= MAX_EXCERPT_LENGTH


def is_quoted(excerpt: str, chunk: Document) -> bool:
    """Check every quote in the excerpt. The app joins quotes and cuts long ones with "…"."""
    parts = [part for part in excerpt.split("…") if part.strip()]
    return bool(parts) and all(
        find_quote(part, chunk) is not None if len(part.split()) >= MIN_QUOTE_WORDS
        # Cutting a long excerpt can leave a last part that is too short for find_quote.
        else normalise(part) in normalise(chunk.page_content)
        for part in parts
    )


def test_committed_examples_quote_the_handbook_word_for_word(saved):
    index_path = PROJECT / INDEX_PATH
    if not index_path.is_file():
        pytest.skip("Needs data/index.json, which is not on GitHub.")
    chunks = json.loads(index_path.read_text(encoding="utf-8"))["chunks"]
    for example in saved:
        for source in example.answer.sources:
            pages = [page.model_dump() for page in source.pages]
            same_place = [Document(chunk["text"]) for chunk in chunks
                          if chunk["heading"] == source.heading and chunk["pages"] == pages]
            assert any(is_quoted(source.excerpt, chunk) for chunk in same_place), source.excerpt
