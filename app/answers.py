"""What the app sends back for a question, and the one function that gets it."""

import logging
from typing import Literal

from pydantic import BaseModel

logger = logging.getLogger("uvicorn.error")


class Page(BaseModel):
    printed_page: int  # the number shown on the page
    pdf_page: int  # the number used in links: file.pdf#page=N


class Source(BaseModel):
    pages: list[Page]
    heading: str
    excerpt: str  # quoted from the handbook and checked against it


class Answer(BaseModel):
    answered: bool
    language: Literal["en", "fil"]  # of the text, for the page's lang attribute
    text: str
    sources: list[Source]
    searched_again: bool


def describe(error: BaseException | None) -> str:
    """Name the error and its causes, without messages: those could contain the question."""
    names = []
    while error:
        code = getattr(error, "code", None)
        names.append(type(error).__name__ + (f" {code}" if code else ""))
        error = error.__cause__
    return " from ".join(names)


def answer_question(graph, question: str) -> Answer:
    """Ask the pipeline. Used for live questions and to make the saved examples."""
    result = graph.invoke({"question": question, "search_query": question})
    if error := result.get("second_round_error"):
        logger.warning("Second round failed, so the refusal stands: %s", describe(error))
    return Answer(
        answered=result["answered"],
        language=result["language"],
        text=result["text"],
        sources=[
            Source(**source.chunk.metadata, excerpt=source.excerpt)
            for source in result["sources"]
        ],
        searched_again=result["searched_again"],
    )
