"""The web API. Run it with: uvicorn app.main:app"""

import logging
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from langchain_core.documents import Document
from pydantic import BaseModel, StringConstraints

from app.config import Settings, load_settings
from app.graph import build_graph
from app.index import load_store
from app.models import make_chat_models, make_embeddings

HOME_PAGE = Path(__file__).parent.parent / "static" / "index.html"
EXCERPT_LENGTH = 280

logger = logging.getLogger("uvicorn.error")


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]


class Page(BaseModel):
    printed_page: int  # the number shown on the page
    pdf_page: int  # the number used in links: file.pdf#page=N


class Source(BaseModel):
    pages: list[Page]
    heading: str
    excerpt: str


class Answer(BaseModel):
    answered: bool
    text: str
    sources: list[Source]
    searched_again: bool


def make_excerpt(text: str) -> str:
    text = text.split("\nNote ")[0]  # leave out the footnotes at the end
    text = " ".join(re.sub(r"\[note \w+\]", "", text).split())
    if len(text) <= EXCERPT_LENGTH:
        return text
    return text[:EXCERPT_LENGTH].rsplit(" ", 1)[0] + "…"


def make_source(chunk: Document) -> Source:
    return Source(
        pages=chunk.metadata["pages"],
        heading=chunk.metadata["heading"],
        excerpt=make_excerpt(chunk.page_content),
    )


def require_invite(request: Request, x_invite_code: Annotated[str, Header()] = "") -> None:
    expected = request.app.state.settings.invite_code
    matches = secrets.compare_digest(x_invite_code.encode(), expected.encode())
    # With no code set on the server, refuse everyone instead of letting everyone in.
    if not expected or not matches:
        raise HTTPException(401, "Live questions need a valid invite link.")


def create_app(settings: Settings | None = None, chat_models=None, embeddings=None) -> FastAPI:
    """Build the app. Tests pass in their own settings and fake models."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings or load_settings()
        search_model = embeddings or make_embeddings(app.state.settings)
        store = load_store(
            app.state.settings.index_path, app.state.settings.embedding_model, search_model
        )
        app.state.graph = build_graph(store, chat_models or make_chat_models(app.state.settings))
        yield

    app = FastAPI(title="CiteWise", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def bad_question(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Type a question of 1 to 300 characters."}, 422)

    @app.post("/api/ask", dependencies=[Depends(require_invite)])
    def ask(body: Question, request: Request) -> Answer:
        try:
            result = request.app.state.graph.invoke(
                {"question": body.question, "search_query": body.question}
            )
        except Exception as error:
            # Log only the kind of error: its message could contain the question.
            code = getattr(error.__cause__, "code", "none")
            logger.error("Question failed: %s (API code: %s)", type(error).__name__, code)
            raise HTTPException(
                503, "The AI service is not available right now. Please try again later."
            ) from None
        return Answer(
            answered=result["answered"],
            text=result["text"],
            sources=[make_source(chunk) for chunk in result["sources"]],
            searched_again=False,
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        if not HOME_PAGE.is_file():
            raise HTTPException(404, "The page is not built yet.")
        return FileResponse(HOME_PAGE)

    return app


app = create_app()
