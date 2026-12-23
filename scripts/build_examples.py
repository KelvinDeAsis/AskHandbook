"""Ask the example questions with the real AI service and save the answers.

    python -m scripts.build_examples

It needs data/index.json and GEMINI_API_KEY, and uses the free quota. Read the answers it prints
before committing data/examples.json. If anything goes wrong, the old file stays as it is.
"""

import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.answers import Answer, answer_question, describe
from app.config import load_settings
from app.examples import Example, SavedExamples
from app.graph import build_graph
from app.index import load_store
from app.models import make_chat_models, make_embeddings

# Each question, and whether the handbook answers it.
QUESTIONS = [
    ("Kasama ba ang overtime pay sa computation ng 13th month pay?", True),
    ("When should 13th month pay be given?", True),
    ("Do I get 13th month pay if I resigned?", True),
    ("How much extra is overtime pay on a regular workday?", True),
    ("Ilang araw ang paternity leave?", True),
    ("How many days of notice must I give before I resign?", False),
]
SECONDS_BETWEEN_QUESTIONS = 10  # the free quota also has a limit per minute


def show(question: str, answer: Answer) -> None:
    print(f"\nQ: {question}\nA: {answer.text}")
    for source in answer.sources:
        pages = ", ".join(str(page.printed_page) for page in source.pages)
        print(f"   [{source.heading}, page {pages}] {source.excerpt}")


def main() -> None:
    # Without this, printing "₱" can crash on Windows, after the quota is already used.
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        settings = load_settings()
        store = load_store(settings, make_embeddings(settings))
        graph = build_graph(store, make_chat_models(settings))
    except RuntimeError as error:
        sys.exit(str(error))

    examples = []
    for question, should_answer in QUESTIONS:
        if examples:
            time.sleep(SECONDS_BETWEEN_QUESTIONS)
        try:
            answer = answer_question(graph, question)
        except Exception as error:
            sys.exit(f"\nFailed on: {question}\n{describe(error)}\nNothing was saved.")
        show(question, answer)
        if answer.answered != should_answer:
            expected = "an answer" if should_answer else "a refusal"
            sys.exit(f"\nWrong result for: {question}\nThe script expected {expected}. "
                     "Nothing was saved.")
        examples.append(Example(question=question, answer=answer))

    saved = SavedExamples(saved_on=datetime.now(ZoneInfo("Asia/Manila")).date(), examples=examples)
    path = Path(settings.examples_path)
    path.write_text(saved.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
