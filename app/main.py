"""The web API. Run it with: uvicorn app.main:app"""

import base64
import hashlib
import logging
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, StringConstraints

from app.answers import Answer, answer_question, describe
from app.config import Settings, load_settings
from app.examples import SavedExamples, load_examples
from app.graph import build_graph
from app.index import load_store
from app.limits import QuestionLimiter, TooManyQuestions
from app.models import make_chat_models, make_embeddings

HOME_PAGE = Path(__file__).parent.parent / "static" / "index.html"
FAVICON = HOME_PAGE.with_name("favicon.svg")

logger = logging.getLogger("uvicorn.error")


class Question(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]


def content_security_policy() -> str:
    """Allow only this site, plus the exact style and script written inside the page.

    Restart the app after changing the page, or the browser will block the new version.
    """
    page = HOME_PAGE.read_text(encoding="utf-8") if HOME_PAGE.is_file() else ""

    def allow(tag: str) -> str:
        blocks = re.findall(rf"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
        hashes = [base64.b64encode(hashlib.sha256(b.encode()).digest()).decode() for b in blocks]
        return " ".join(["'self'", *(f"'sha256-{value}'" for value in hashes)])

    return (
        f"default-src 'self'; script-src {allow('script')}; style-src {allow('style')}; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )


def require_invite(request: Request, x_invite_code: Annotated[str, Header()] = "") -> None:
    expected = request.app.state.settings.invite_code
    matches = secrets.compare_digest(x_invite_code.encode(), expected.encode())
    # With no code set on the server, refuse everyone instead of letting everyone in.
    if not expected or not matches:
        raise HTTPException(401, "Live questions need a valid invite link. "
                                 "You can still read the saved examples.")


def create_app(settings: Settings | None = None, chat_models=None, embeddings=None,
               limiter: QuestionLimiter | None = None) -> FastAPI:
    """Build the app. Tests pass in their own settings, fake models and a fake clock."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings or load_settings()
        app.state.limiter = limiter or QuestionLimiter(
            app.state.settings.questions_per_minute, app.state.settings.questions_per_day)
        search_model = embeddings or make_embeddings(app.state.settings)
        store = load_store(app.state.settings, search_model)
        app.state.graph = build_graph(store, chat_models or make_chat_models(app.state.settings))
        app.state.examples = load_examples(app.state.settings.examples_path)
        yield

    # The API docs pages load scripts from other sites, so they are off.
    app = FastAPI(title="AskHandbook", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None,
                  max_body_size=4096)  # far more than one question needs
    security_headers = {
        "Content-Security-Policy": content_security_policy(),
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
    }

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.update(security_headers)
        return response

    @app.exception_handler(RequestValidationError)
    async def bad_question(request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "Type a question of 1 to 300 characters."}, 422)

    @app.post("/api/ask", dependencies=[Depends(require_invite)])
    def ask(body: Question, request: Request) -> Answer:
        # The invite code and the question are valid here, so nothing else uses up the limits.
        # A question whose AI call fails still counts, because its calls were made.
        try:
            request.app.state.limiter.count()
        except TooManyQuestions as limit:
            raise HTTPException(
                429, str(limit), headers={"Retry-After": str(limit.retry_after)}
            ) from None
        try:
            return answer_question(request.app.state.graph, body.question)
        except Exception as error:
            logger.error("Question failed: %s", describe(error))
            raise HTTPException(
                503, "The AI service is not available right now. Please try again later. "
                     "You can still read the saved examples."
            ) from None

    @app.get("/api/examples")
    def examples(request: Request) -> SavedExamples:
        return request.app.state.examples

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        if not HOME_PAGE.is_file():
            raise HTTPException(404, "The page is not built yet.")
        return FileResponse(HOME_PAGE)

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon() -> FileResponse:
        if not FAVICON.is_file():
            raise HTTPException(404, "The icon is not made yet.")
        return FileResponse(FAVICON, media_type="image/svg+xml")

    return app


app = create_app()
