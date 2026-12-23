"""Tests for POST /api/ask, with fake models and a tiny made-up index."""

import base64
import hashlib
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app import main
from app.config import Settings
from app.graph import CHUNKS_PER_SEARCH, shorten
from app.index import Chunk, save_index
from app.main import create_app

INVITE = "let-me-in"
CHUNKS = [
    Chunk("c001", "1. TEA > A. Breaks", "Tea is at three. [note a]\nNote a: Made up.",
          [{"printed_page": 4, "pdf_page": 14}]),
    Chunk("c002", "2. CAKE > B. Slices",
          "Everyone gets one\nslice, [note b] at 130% of the “usual size”. Late guests get none.",
          [{"printed_page": 7, "pdf_page": 17}, {"printed_page": 8, "pdf_page": 18}]),
    Chunk("c003", "2. HOLIDAY PAY > D. Rates",
          "2. For work done during the regular holiday, pay 200% of the wage.\n"
          "4. For work done during a double regular holiday, pay 200% of the wage. "
          "(basic wage x 300%)", [{"printed_page": 18, "pdf_page": 28}]),
    *[Chunk(f"c{n:03}", "3. FILLER", "Nothing about tea here.",
            [{"printed_page": 9, "pdf_page": 19}]) for n in range(4, CHUNKS_PER_SEARCH + 1)],
    # The least similar chunks: in the index, but only a second search retrieves them.
    Chunk("c098", "4. PIE > B. Crusts", "Crusts are thin.",
          [{"printed_page": 11, "pdf_page": 21}]),
    Chunk("c099", "4. PIE > A. Pies", "Pies are served at noon.",
          [{"printed_page": 10, "pdf_page": 20}]),
]
VECTORS = [[1, 0]] * CHUNKS_PER_SEARCH + [[0, -1], [-1, 0]]
TEA = ("c001", "Tea is at three.")
PIE = ("c099", "Pies are served at noon.")


class FakeEmbeddings(Embeddings):
    """Puts every query next to the first chunk, except the ones below. Never embeds documents."""

    results = {"pie time": [-1.0, 0.0], "crust time": [0.1, -1.0],
               "broken search": RuntimeError("no result for: broken search")}

    def __init__(self):
        self.queries = []

    def embed_query(self, text):
        self.queries.append(text)
        result = self.results.get(text, [1.0, 0.1])
        if isinstance(result, Exception):
            raise result
        return result

    def embed_documents(self, texts):
        raise AssertionError("The app must not embed the handbook")


class FakeChat:
    """Replies with fixed text, in the shape the real model gives with include_raw=True.

    A list holds one reply per call. Anything else is the reply to every call.
    """

    def __init__(self, replies):
        self.replies = replies
        self.prompts = []

    def with_structured_output(self, schema, include_raw=False):
        assert include_raw
        def answer(messages):
            self.prompts.append(messages)
            reply = self.replies
            if isinstance(reply, list):
                reply = reply[len(self.prompts) - 1]
            if isinstance(reply, Exception):
                raise reply
            return {"raw": AIMessage(reply), "parsed": None, "parsing_error": None}

        return RunnableLambda(answer)


def reply(answered=True, text="At three.", sources=None, better_query="", language="English"):
    if sources is None:
        sources = [TEA] if answered else []
    return json.dumps({
        "language": language, "answered": answered, "text": text, "better_query": better_query,
        "sources": [{"chunk_id": chunk_id, "quote": quote} for chunk_id, quote in sources],
    })


def refusal(better_query="pie time", **changes):
    return reply(answered=False, text="", better_query=better_query, **changes)


REFUSAL = {
    "answered": False,
    "language": "en",
    "text": "I couldn't find enough support in this handbook.",
    "sources": [],
}

# Replies that must never reach the visitor, neither as an answer nor as a refusal.
BAD_REPLIES = [
    RuntimeError("quota used up"),
    "not json",
    '{"text": "no other fields"}',
    '{"language": "English", "answered": false',  # cut off
    reply(answered=False)[:-1],  # cut off at the last character
    reply(text="  "),
    reply(sources=[]),
    reply(answered=False, sources=[TEA]),  # contradicts itself
    reply(sources=[("c999", "Tea is at three.")]),  # no such chunk
    reply(sources=[("c099", "Pies are served at noon.")]),  # real, but not retrieved
    reply(sources=[("c002", "Tea is at three.")]),  # quote from another chunk
    reply(sources=[("c001", "Tea is at four.")]),  # quote that is nowhere
    reply(sources=[("c002", "30% of the usual size")]),  # cuts a number: the text says 130%
    reply(sources=[("c001", "")]),
    reply(sources=[("c001", "Tea")]),  # too short to support anything
]


def fake_settings(index_path, **changes):
    return Settings(**{"embedding_model": "fake-embedding", "handbook_sha256": "fake-hash",
                       "index_path": index_path, **changes})


@pytest.fixture
def index_path(tmp_path):
    path = tmp_path / "index.json"
    save_index(path, "fake-hash", "fake-embedding", CHUNKS, np.array(VECTORS))
    return path


@pytest.fixture
def ask(index_path):
    def send(chat_reply=None, question="When is tea?", code=INVITE, invite_code=INVITE,
             backup_reply=None):
        chat = FakeChat(chat_reply if chat_reply is not None else reply())
        backup = FakeChat(backup_reply)
        chats = [chat] if backup_reply is None else [chat, backup]
        embeddings = FakeEmbeddings()
        settings = fake_settings(index_path, invite_code=invite_code)
        headers = {} if code is None else {"X-Invite-Code": code}
        with TestClient(create_app(settings, chats, embeddings)) as client:
            response = client.post("/api/ask", json={"question": question}, headers=headers)
        response.chat, response.backup, response.queries = chat, backup, embeddings.queries
        return response

    return send


def test_answer_with_its_page(ask):
    response = ask()
    assert response.status_code == 200
    assert response.json() == {
        "answered": True,
        "language": "en",
        "text": "At three.",
        "sources": [{
            "pages": [{"printed_page": 4, "pdf_page": 14}],
            "heading": "1. TEA > A. Breaks",
            "excerpt": "Tea is at three.",
        }],
        "searched_again": False,
    }


def test_source_that_spans_two_pages(ask):
    sources = ask(reply(sources=[("c002", "Late guests get none.")])).json()["sources"]
    assert [page["printed_page"] for page in sources[0]["pages"]] == [7, 8]


def test_model_sees_the_question_and_the_handbook_text(ask):
    messages = ask().chat.prompts[0]
    assert "When is tea?" in messages[-1].content
    assert "Tea is at three." in messages[-1].content


def test_only_verified_sources_are_shown(ask):
    response = ask(reply(sources=[("c999", "Tea is at three."), ("c002", "Tea is at three."), TEA]))
    assert [source["heading"] for source in response.json()["sources"]] == ["1. TEA > A. Breaks"]


def test_quote_may_differ_in_spaces_quote_marks_and_note_markers(ask):
    quote = 'Everyone gets  one slice, at 130% of the "usual size".'
    sources = ask(reply(sources=[("c002", quote)])).json()["sources"]
    assert sources[0]["excerpt"] == 'Everyone gets one slice, at 130% of the "usual size".'


@pytest.mark.parametrize(("language", "start"), [
    ("English", "Note:"), ("Filipino", "Paalala:"), ("Taglish", "Paalala:"),
])
def test_note_is_added_when_the_contradictory_section_is_cited(ask, language, start):
    citation = ("c003", "pay 200% of the wage")
    answer = ask(reply(sources=[citation], language=language)).json()["text"]
    assert answer.startswith("At three.\n\n" + start)
    assert "300%" in answer


def test_no_note_when_another_section_is_cited(ask):
    assert ask(reply()).json()["text"] == "At three."


def test_quotes_from_one_chunk_are_merged_in_handbook_order(ask):
    sources = ask(reply(sources=[
        ("c002", "Late guests get none."),
        ("c002", "Everyone gets one slice"),
        ("c002", "Late guests get none."),
        ("c002", "guests get none"),
    ])).json()["sources"]
    assert [s["excerpt"] for s in sources] == ["Everyone gets one slice … Late guests get none."]


@pytest.mark.parametrize("bad_reply", BAD_REPLIES)
def test_service_failures_are_503_not_refusals(ask, bad_reply):
    response = ask(bad_reply)
    assert response.status_code == 503
    assert "try again" in response.json()["detail"].lower()
    assert "quota used up" not in response.text


@pytest.mark.parametrize("bad_reply", BAD_REPLIES)
def test_backup_model_answers_when_the_first_one_fails(ask, bad_reply):
    response = ask(bad_reply, backup_reply=reply(text="From the backup."))
    assert response.status_code == 200
    assert response.json()["text"] == "From the backup."


def test_backup_model_is_not_asked_after_a_good_answer_or_a_refusal(ask):
    for first_reply in (reply(), reply(answered=False, text="", sources=[])):
        response = ask(first_reply, backup_reply=reply(text="From the backup."))
        assert response.json()["text"] != "From the backup."
        assert response.backup.prompts == []


def test_503_when_both_models_fail(ask):
    assert ask(RuntimeError("busy"), backup_reply=RuntimeError("busy")).status_code == 503


def test_explicit_refusal(ask):
    response = ask(reply(answered=False, text="Something else"))
    assert response.status_code == 200
    assert response.json() == {**REFUSAL, "searched_again": False}


def test_second_search_finds_the_answer(ask):
    response = ask([refusal(" pie time "), reply(text="At noon.", sources=[PIE])])
    assert response.status_code == 200
    assert response.json() == {
        "answered": True,
        "language": "en",
        "text": "At noon.",
        "sources": [{
            "pages": [{"printed_page": 10, "pdf_page": 20}],
            "heading": "4. PIE > A. Pies",
            "excerpt": "Pies are served at noon.",
        }],
        "searched_again": True,
    }
    assert response.queries == ["When is tea?", "pie time"]
    first, second = [messages[-1].content for messages in response.chat.prompts]
    assert "c099" not in first
    assert "When is tea?" in second
    assert TEA[1] in second and PIE[1] in second
    for chunk_id in [f"c{n:03}" for n in range(1, CHUNKS_PER_SEARCH + 1)] + ["c099"]:
        assert second.count(f'<chunk id="{chunk_id}"') == 1


def test_second_answer_shows_only_real_quotes_from_both_searches(ask):
    invented = ("c099", "Pies are free on Mondays.")
    answer = ask([refusal(), reply(sources=[PIE, invented, TEA])]).json()
    assert [s["excerpt"] for s in answer["sources"]] == [TEA[1], PIE[1]]


@pytest.mark.parametrize("first_reply", [reply(better_query="pie time"), refusal(""), refusal(" ")])
def test_no_second_search_after_an_answer_or_without_a_better_query(ask, first_reply):
    response = ask(first_reply)
    assert response.status_code == 200
    assert response.json()["searched_again"] is False
    assert len(response.queries) == len(response.chat.prompts) == 1


def test_only_one_extra_search_even_if_another_query_is_offered(ask, caplog):
    response = ask([refusal(), refusal("crust time")])
    assert response.json() == {**REFUSAL, "searched_again": True}
    assert response.queries == ["When is tea?", "pie time"]
    assert len(response.chat.prompts) == 2
    assert caplog.records == []


def test_refusal_after_the_second_search_keeps_the_language_and_the_wage_site(ask):
    text = ask([refusal(), refusal(language="Taglish")], question="Minimum wage?").json()["text"]
    assert text.startswith("Wala akong nakitang")
    assert "https://nwpc.dole.gov.ph" in text


def test_model_is_not_asked_again_without_new_chunks(ask, caplog):
    response = ask(refusal("tea time"))
    assert response.json() == {**REFUSAL, "searched_again": True}
    assert response.queries == ["When is tea?", "tea time"]
    assert len(response.chat.prompts) == 1
    assert caplog.records == []


@pytest.mark.parametrize("bad_reply", BAD_REPLIES)
def test_failure_after_the_second_search_gives_the_refusal(ask, bad_reply):
    response = ask([refusal("crust time"), bad_reply], backup_reply=bad_reply)
    assert response.status_code == 200
    assert response.json() == {**REFUSAL, "searched_again": True}
    assert len(response.chat.prompts) == 2
    assert len(response.backup.prompts) == 1


def test_backup_model_answers_after_the_second_search(ask, caplog):
    response = ask([refusal(), RuntimeError("busy")], backup_reply=reply(sources=[PIE]))
    assert response.json()["answered"] is True
    assert response.json()["searched_again"] is True
    assert caplog.records == []


def test_refusal_by_the_backup_model_also_starts_a_second_search(ask):
    response = ask([RuntimeError("busy"), reply(sources=[PIE])], backup_reply=refusal())
    assert response.json()["answered"] is True
    assert response.json()["searched_again"] is True
    assert len(response.backup.prompts) == 1  # the second round starts with the main model


def test_most_calls_one_question_can_make(ask):
    response = ask(RuntimeError("busy"), backup_reply=[refusal(), refusal("crust time")])
    assert response.json() == {**REFUSAL, "searched_again": True}
    assert len(response.chat.prompts) == len(response.backup.prompts) == 2
    assert len(response.queries) == 2


def test_failed_second_search_gives_the_refusal(ask):
    response = ask(refusal("broken search"))
    assert response.status_code == 200
    assert response.json() == {**REFUSAL, "searched_again": False}
    assert len(response.chat.prompts) == 1


@pytest.mark.parametrize(("better_query", "names"), [
    ("pie time", "ServiceFailure from RuntimeError"), ("broken search", "RuntimeError"),
])
def test_failure_behind_a_refusal_is_logged_without_the_question(ask, caplog, better_query, names):
    caplog.set_level("DEBUG")
    ask([refusal(better_query), RuntimeError("failed on: When is tea?")])
    [record] = [r for r in caplog.records if r.name == "uvicorn.error"]
    assert record.levelname == "WARNING"
    assert record.getMessage().endswith(": " + names)
    assert "tea" not in caplog.text and better_query not in caplog.text


def test_failed_first_search_is_503(ask):
    response = ask(question="broken search")
    assert response.status_code == 503
    assert response.chat.prompts == []


@pytest.mark.parametrize("question", [
    "What is the minimum wage?", "Magkano ang pinakamababang sahod?",
])
def test_minimum_wage_refusal_still_points_to_the_wage_site(ask, question):
    answer = ask(reply(answered=False), question=question).json()
    assert answer["answered"] is False
    assert "https://nwpc.dole.gov.ph" in answer["text"]


def test_other_refusals_do_not_mention_the_wage_site(ask):
    answer = ask(reply(answered=False), question="Minimum length of service?").json()
    assert "nwpc" not in answer["text"]


def test_long_excerpts_are_cut_between_words():
    assert shorten("short") == "short"
    assert shorten("word " * 200) == "word " * 119 + "word…"


def test_large_request_is_refused_before_it_is_read(ask):
    assert ask(question="x" * 5000, code="wrong").status_code == 413


@pytest.mark.parametrize("language", ["Filipino", "Taglish"])
def test_filipino_and_taglish_replies(ask, language):
    assert ask(reply(language=language)).json()["language"] == "fil"
    refusal = ask(reply(answered=False, language=language)).json()
    assert refusal["language"] == "fil"
    assert refusal["text"] == "Wala akong nakitang sapat na batayan sa handbook na ito."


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
    app = create_app(fake_settings(index_path), [FakeChat("")], FakeEmbeddings())
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_security_headers_and_no_api_docs(index_path, tmp_path, monkeypatch):
    page = tmp_path / "index.html"
    page.write_text("<style>\na {}\n</style><script>\nlet a;\n</script>", encoding="utf-8")
    monkeypatch.setattr(main, "HOME_PAGE", page)
    app = create_app(fake_settings(index_path), [FakeChat("")], FakeEmbeddings())
    with TestClient(app) as client:
        responses = {path: client.get(path) for path in
                     ("/", "/health", "/api/ask", "/docs", "/redoc", "/openapi.json")}
        responses["refused"] = client.post("/api/ask", json={"question": "Hi"})
    for response in responses.values():
        policy = response.headers["Content-Security-Policy"]
        for rule in ("default-src 'self'", "frame-ancestors 'none'", "base-uri 'none'",
                     "form-action 'self'"):
            assert rule in policy
        assert "unsafe-inline" not in policy
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Referrer-Policy"] == "no-referrer"
    assert responses["/"].status_code == 200
    for inline in (b"\na {}\n", b"\nlet a;\n"):
        assert base64.b64encode(hashlib.sha256(inline).digest()).decode() in policy
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert responses[path].status_code == 404


@pytest.mark.parametrize(("changes", "message"), [
    ({"embedding_model": "another-model"}, "another-model"),
    ({"index_path": "missing.json"}, "missing.json"),
    ({"handbook_sha256": "another-pdf"}, "another PDF"),
])
def test_app_does_not_start_with_a_bad_index(index_path, changes, message):
    settings = fake_settings(**{"index_path": index_path, **changes})
    with pytest.raises(RuntimeError, match=message):
        with TestClient(create_app(settings, [FakeChat("")], FakeEmbeddings())):
            pass
