"""The saved examples: real answers from this app, which anyone can read without using the AI."""

from datetime import date
from pathlib import Path

from pydantic import BaseModel

from app.answers import Answer


class Example(BaseModel):
    question: str
    answer: Answer


class SavedExamples(BaseModel):
    saved_on: date
    examples: list[Example]


def load_examples(path) -> SavedExamples:
    path = Path(path)
    if not path.is_file():
        raise RuntimeError(
            f"No saved examples at {path}. Make them with scripts/build_examples.py.")
    return SavedExamples.model_validate_json(path.read_bytes())
