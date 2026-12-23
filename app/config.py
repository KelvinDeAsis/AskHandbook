"""Settings, read from environment variables (or a local .env file)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

CHAT_MODEL = "gemini-3.5-flash-lite"
BACKUP_CHAT_MODEL = "gemini-3.1-flash-lite"  # used when the first one is busy
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_SIZE = 768
INDEX_PATH = "data/index.json"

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
    handbook_sha256: str = HANDBOOK_SHA256  # not an environment variable; tests change it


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
    )
