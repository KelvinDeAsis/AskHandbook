"""Settings, read from environment variables (or a local .env file)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

CHAT_MODEL = "gemini-3.5-flash-lite"
BACKUP_CHAT_MODEL = "gemini-3.1-flash-lite"  # used when the first one is busy
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_SIZE = 768
INDEX_PATH = "data/index.json"
EXAMPLES_PATH = "data/examples.json"

# Google does not publish the free limits for these models, so these are careful guesses. One
# question makes at most 2 calls to each chat model and 2 to the embedding model. So 5 questions make
# at most 10 calls to each, and 50 make at most 100. A slow question can make some of them in the
# next minute or day, so this is a budget, not an exact cap.
QUESTIONS_PER_MINUTE = 5
QUESTIONS_PER_DAY = 50

# The one PDF this app is about. Another edition has other pages, tables and rules.
HANDBOOK_SHA256 = "30114de4a7862244c5f114c7e7ee47147fb1eed3ee6758109901016826e91674"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = ""
    invite_code: str = ""
    chat_model: str = CHAT_MODEL
    backup_chat_model: str = BACKUP_CHAT_MODEL
    embedding_model: str = EMBEDDING_MODEL
    index_path: str = INDEX_PATH
    questions_per_minute: int = QUESTIONS_PER_MINUTE
    questions_per_day: int = QUESTIONS_PER_DAY
    # These two are not environment variables. Only tests change them.
    examples_path: str = EXAMPLES_PATH
    handbook_sha256: str = HANDBOOK_SHA256


def read_limit(name: str, default: int) -> int:
    value = (os.getenv(name) or "").strip()
    if not value:
        return default
    if not (value.isascii() and value.isdigit() and int(value) >= 1):
        raise RuntimeError(f"{name} must be a whole number of 1 or more, not {value!r}.")
    return int(value)


def load_settings() -> Settings:
    load_dotenv()
    # "or" makes an empty value in .env count as unset.
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY") or "",
        invite_code=os.getenv("INVITE_CODE") or "",
        chat_model=os.getenv("CHAT_MODEL") or CHAT_MODEL,
        backup_chat_model=os.getenv("BACKUP_CHAT_MODEL") or BACKUP_CHAT_MODEL,
        embedding_model=os.getenv("EMBEDDING_MODEL") or EMBEDDING_MODEL,
        index_path=os.getenv("INDEX_PATH") or INDEX_PATH,
        questions_per_minute=read_limit("QUESTIONS_PER_MINUTE", QUESTIONS_PER_MINUTE),
        questions_per_day=read_limit("QUESTIONS_PER_DAY", QUESTIONS_PER_DAY),
    )
