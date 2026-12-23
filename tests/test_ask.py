"""Tests for POST /api/ask, with fake models and a tiny made-up index."""

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.runnables import RunnableLambda

from app.config import Settings
from app.index import Chunk, save_index
from app.main import create_app

INVITE = "let-me-in"
CHUNKS = [
    Chunk("c001", "1. TEA > A. Breaks", "Tea is at three. [note a]\nNote a: Made up.",
          [{"printed_page": 4, "pdf_page": 14}]),
    Chunk("c002", "2. CAKE > B. Slices", "Everyone gets one slice.",
          [{"printed_page": 7, "pdf_page": 17}, {"printed_page": 8, "pdf_page": 18}]),
]


class FakeEmbeddings(Embeddings):
    """Puts every question next to the first chunk, and refuses to embed documents."""

    def embed_query(self, text):
        return [1.0, 0.1]

    def embed_documents(self, texts):
        raise AssertionError("The app must not embed the handbook")


class FakeChat:
    """Replies with fixed text, parsed the same way the real model's reply is."""

    def __init__(self, reply):
        self.reply = reply
        self.prompts = []

    def with_structured_output(self, schema):
        def answer(messages):
            self.prompts.append(messages)
            if isinstance(self.reply, Exception):
                raise self.reply
            return PydanticOutputParser(pydantic_object=schema).parse(self.reply)

        return RunnableLambda(answer)


def reply(answered=True, text="At three.", chunk_ids=("c001",), better_query=""):
    return json.dumps({"language": "English", "answered": answered, "text": text,
                       "chunk_ids": list(chunk_ids), "better_query": better_query})


@pytest.fixture
def index_path(tmp_path):
    path = tmp_path / "index.json"
    save_index(path, "hash", "fake-embedding", CHUNKS, np.eye(2))
    return path


@pytest.fixture
def ask(index_path):
    def send(chat_reply=None, question="When is tea?", code=INVITE, invite_code=INVITE,
             backup_reply=None):
        chat = FakeChat(chat_reply if chat_reply is not None else reply())
        chats = [chat] if backup_reply is None else [chat, FakeChat(backup_reply)]
        settings = Settings(invite_code=invite_code, embedding_model="fake-embedding",
                            index_path=index_path)
        headers = {} if code is None else {"X-Invite-Code": code}
        with TestClient(create_app(settings, chats, FakeEmbeddings())) as client:
            response = client.post("/api/ask", json={"question": question}, headers=headers)
        response.chat = chat
        return response

    return send


def test_answer_with_its_page(ask):
    response = ask()
    assert response.status_code == 200
    assert response.json() == {
        "answered": True,
        "text": "At three.",
        "sources": [{
            "pages": [{"printed_page": 4, "pdf_page": 14}],
            "heading": "1. TEA > A. Breaks",
            "excerpt": "Tea is at three.",
        }],
        "searched_again": False,
    }


def test_source_that_spans_two_pages(ask):
    sources = ask(reply(chunk_ids=["c002"])).json()["sources"]
    assert [page["printed_page"] for page in sources[0]["pages"]] == [7, 8]


def test_model_sees_the_question_and_the_handbook_text(ask):
    messages = ask().chat.prompts[0]
    assert "When is tea?" in messages[-1].content
    assert "Tea is at three." in messages[-1].content


def test_invented_and_repeated_chunk_ids_are_dropped(ask):
    response = ask(reply(chunk_ids=["c999", "c002", "c002"]))
    assert [source["heading"] for source in response.json()["sources"]] == ["2. CAKE > B. Slices"]


@pytest.mark.parametrize("bad_reply", [
    reply(chunk_ids=["c999"]),
    reply(chunk_ids=[]),
    reply(text="  "),
    "not json",
    '{"text": "no other fields"}',
    RuntimeError("quota used up"),
])
def test_service_failures_are_503_not_refusals(ask, bad_reply):
    response = ask(bad_reply)
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()
    assert "quota used up" not in response.text


@pytest.mark.parametrize("bad_reply", [RuntimeError("busy"), "not json"])
def test_backup_model_answers_when_the_first_one_fails(ask, bad_reply):
    response = ask(bad_reply, backup_reply=reply(text="From the backup."))
    assert response.status_code == 200
    assert response.json()["text"] == "From the backup."


def test_503_when_both_models_fail(ask):
    assert ask(RuntimeError("busy"), backup_reply=RuntimeError("busy")).status_code == 503


def test_explicit_refusal(ask):
    response = ask(reply(answered=False, text="Something else", better_query="tea time"))
    assert response.status_code == 200
    assert response.json() == {
        "answered": False,
        "text": "I couldn't find enough support in this handbook.",
        "sources": [],
        "searched_again": False,
    }


@pytest.mark.parametrize(("code", "invite_code"), [
    (None, INVITE), ("wrong", INVITE), ("", INVITE), ("", ""), (None, ""), ("anything", ""),
])
def test_missing_or_wrong_invite_code(ask, code, invite_code):
    response = ask(code=code, invite_code=invite_code)
    assert response.status_code == 401
    assert "invite" in response.json()["detail"]
    assert response.chat.prompts == []


def test_invite_code_is_checked_before_the_question(ask):
    assert ask(question="", code="wrong").status_code == 401


@pytest.mark.parametrize(("question", "status"), [
    ("", 422), ("   \n", 422), ("x" * 300, 200), ("x" * 301, 422),
])
def test_question_length(ask, question, status):
    response = ask(question=question)
    assert response.status_code == status
    if status == 422:
        assert response.json() == {"detail": "Type a question of 1 to 300 characters."}


def test_health(index_path):
    settings = Settings(embedding_model="fake-embedding", index_path=index_path)
    with TestClient(create_app(settings, [FakeChat("")], FakeEmbeddings())) as client:
        assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize(("changes", "message"), [
    ({"embedding_model": "another-model"}, "another-model"),
    ({"index_path": "missing.json"}, "missing.json"),
])
def test_app_does_not_start_with_a_bad_index(index_path, changes, message):
    settings = Settings(**{"embedding_model": "fake-embedding", "index_path": index_path,
                           **changes})
    with pytest.raises(RuntimeError, match=message):
        with TestClient(create_app(settings, [FakeChat("")], FakeEmbeddings())):
            pass
