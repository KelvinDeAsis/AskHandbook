"""The Gemini models: one searches, one writes answers, and one is the backup writer."""

from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from app.config import EMBEDDING_SIZE, Settings


def _require_key(settings: Settings) -> str:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to .env or the environment.")
    return settings.gemini_api_key


def make_chat_models(settings: Settings) -> list[ChatGoogleGenerativeAI]:
    """The main model, then the backup. Free models are often too busy to answer."""
    return [
        ChatGoogleGenerativeAI(
            model=name,
            google_api_key=_require_key(settings),
            max_retries=1,  # One attempt, no retries. In this library, 0 means "use the default".
            timeout=20,
        )
        for name in (settings.chat_model, settings.backup_chat_model)
    ]


def make_embeddings(settings: Settings) -> GoogleGenerativeAIEmbeddings:
    # This class makes one attempt per call, so there are no retries to turn off.
    return GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        google_api_key=_require_key(settings),
        output_dimensionality=EMBEDDING_SIZE,
    )
