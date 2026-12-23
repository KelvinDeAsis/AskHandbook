"""Fake models, a tiny made-up index and made-up examples, shared by the tests."""

import json
from pathlib import Path

from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app.config import Settings
from app.graph import CHUNKS_PER_SEARCH
from app.index import Chunk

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


# What GET /api/examples must return, and the file it is read from.
EXAMPLES = {
    "saved_on": "2026-12-24",
    "examples": [
        {"question": "Kailan ang tea?", "answer": {
            "answered": True, "language": "fil", "text": "Alas tres.",
            "sources": [{"pages": [{"printed_page": 4, "pdf_page": 14}],
                         "heading": "1. TEA > A. Breaks", "excerpt": "Tea is at three."}],
            "searched_again": False}},
        {"question": "Is there coffee?", "answer": {
            "answered": False, "language": "en",
            "text": "I couldn't find enough support in this handbook.",
            "sources": [], "searched_again": True}},
    ],
}


def fake_settings(index_path, **changes):
    """Settings for the two files that the index_path fixture makes."""
    return Settings(**{"embedding_model": "fake-embedding", "handbook_sha256": "fake-hash",
                       "index_path": index_path,
                       "examples_path": Path(index_path).with_name("examples.json"), **changes})
