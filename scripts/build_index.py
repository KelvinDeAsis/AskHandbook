"""Build data/index.json from the handbook PDF.

    python -m scripts.build_index DOLE-Handbook-2024.pdf --dry-run   # no API key needed
    python -m scripts.build_index DOLE-Handbook-2024.pdf

Both files it writes are ignored by git, because the handbook's text stays off GitHub.
"""

import argparse
import hashlib
import re
import sys
import time
from pathlib import Path

import numpy as np
from pypdf import PdfReader

from app.config import EMBEDDING_SIZE, HANDBOOK_SHA256, load_settings
from app.index import Chunk, save_index
from app.models import make_embeddings
from scripts.chunking import (
    Correction,
    EditorNote,
    Line,
    Skip,
    add_editor_notes,
    correct,
    make_chunks,
    remove_page_number,
    remove_skipped,
    spans_to_lines,
)

PREVIEW_PATH = Path("data/index-preview.txt")

# PDF pages 1 to 14 are the cover, contents and scrambled summary tables. 77 to 81 are the end.
BODY_PAGES = range(15, 77)

# Everything left out of the body pages, with the reason.
WAGE_TABLE = "Minimum wage table: amounts go out of date, and the app links to the wage site."
DAYS_TABLE = "Computation table: how the days in the formula add up. The formula itself stays."
EXAMPLE = "Worked example in pesos: the app gives formulas and does not compute amounts."
SCRAMBLED = "Table whose rows and columns come out mixed up, so amounts could be misread."
DIRECTORY = "Office directory: its two columns come out mixed up, so contacts could be wrong."
SKIPPED = [
    Skip(17, "REGION Link", "BARMM", WAGE_TABLE),
    Skip(20, "Where 365.0", "8.0 Special", DAYS_TABLE),
    Skip(20, "Where 395.0", "10.4 Special", DAYS_TABLE),
    Skip(20, "Where 313.0", "worked)", DAYS_TABLE),
    Skip(21, "Where 261.0", "worked)", DAYS_TABLE),
    Skip(22, "REGION Link", "BARMM", WAGE_TABLE),
    # The line between these two is the formula for unused service incentive leave. It stays.
    Skip(39, "To illustrate", "Total accrued SIL", EXAMPLE),
    Skip(39, "₱3,558.13", "₱3,558.13", EXAMPLE),
    Skip(51, "To illustrate", "Proportionate 13th-month pay (₱", EXAMPLE),
    Skip(66, "Pursuant to PhilHealth", "80,000.00", SCRAMBLED),
    Skip(67, "Year Monthly", "100,000.00", SCRAMBLED),
    Skip(74, "DIRECTORY OF DOLE REGIONAL", "https://ro12", DIRECTORY),
    Skip(75, "CAMANAVA", "ncr_quezoncity", DIRECTORY),
]

# The overtime formulas on printed page 23 lost a multiplication sign: "130% 130%" should be
# "130% x 130%". The handbook's own table on printed page 2 confirms each result.
CORRECTIONS = [
    Correction(33, "130%", "130% x number", "Item 2: 1.3 x 1.3 = 169%"),
    Correction(33, "150%", "130% x number", "Item 3: 1.5 x 1.3 = 195%"),
    Correction(33, "200%", "130% x number", "Item 4: 2 x 1.3 = 260%"),
    Correction(33, "200%", "130% x 130%", "Item 5: 2 x 1.3 x 1.3 = 338%"),
]

# Where the handbook contradicts itself, we keep its words and add a warning.
EDITOR_NOTES = [
    EditorNote(28, "(basic wage x 300%)",
               "On double regular holidays the handbook contradicts itself. The words here say "
               "200%, but the formula here and the rate table on page 2 say 300%. "
               "Check with DOLE."),
]

# gemini-embedding-001 counts each text as a request. This stays near 75 texts a minute.
BATCH_SIZE = 20
SECONDS_BETWEEN_BATCHES = 16


def read_lines(pdf_path: Path) -> list[Line]:
    pages = PdfReader(pdf_path).pages
    lines = []
    for pdf_page in BODY_PAGES:
        spans = []

        def collect(text, user_matrix, text_matrix, font, size, spans=spans):
            real_size = size * abs(text_matrix[3] * user_matrix[3])
            spans.append((text, real_size, "Bold" in str((font or {}).get("/BaseFont"))))

        pages[pdf_page - 1].extract_text(visitor_text=collect)
        lines += remove_page_number(spans_to_lines(spans, pdf_page))
    # One page repeats a heading's letter ("E.") alone on the next line. It means nothing there.
    return [restore_fraction(line) for line in lines if not re.fullmatch(r"[A-Z]\.", line.text)]


def restore_fraction(line: Line) -> Line:
    """Put back the division sign that a formula drawn as a fraction loses in the text."""
    text = re.sub(r"^(EEMR = .*\S) (12 months)$", r"\1 / \2", line.text)
    text = re.sub(r"^(12 months = proportionate)", r"/ \1", text)
    return Line(text, line.pdf_page, line.size, line.bold)


def embed(chunks: list[Chunk], embeddings) -> list[list[float]]:
    texts = [f"{chunk.heading}\n{chunk.text}" for chunk in chunks]
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        if start:
            time.sleep(SECONDS_BETWEEN_BATCHES)
        batch = texts[start:start + BATCH_SIZE]
        try:
            vectors += embeddings.embed_documents(batch)
        except Exception as error:
            sys.exit(
                f"Embedding stopped after {start} of {len(texts)} chunks. No index was written.\n"
                f"{error}\nIf this is a quota error (429), wait a minute, or a day if the daily "
                "limit is used up, then run it again."
            )
        print(f"Embedded {len(vectors)} of {len(texts)} chunks")
    if any(len(vector) != EMBEDDING_SIZE for vector in vectors) or len(vectors) != len(texts):
        sys.exit(f"The model did not return one vector of size {EMBEDDING_SIZE} per chunk.")
    return vectors


def write_preview(chunks: list[Chunk]) -> None:
    parts = []
    for chunk in chunks:
        pages = ", ".join(f"{p['printed_page']} (PDF {p['pdf_page']})" for p in chunk.pages)
        parts.append(f"=== {chunk.id} | {chunk.heading} | page {pages}\n{chunk.text}\n")
    PREVIEW_PATH.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the handbook index.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--dry-run", action="store_true",
                        help=f"write the chunks to {PREVIEW_PATH} without calling any API")
    args = parser.parse_args()
    if not args.pdf.is_file():
        sys.exit(f"No PDF at {args.pdf}")
    pdf_sha256 = hashlib.sha256(args.pdf.read_bytes()).hexdigest()
    if pdf_sha256 != HANDBOOK_SHA256:
        sys.exit(f"{args.pdf} is not the handbook PDF this app was made for (see app/config.py).")

    lines = correct(read_lines(args.pdf), CORRECTIONS)
    lines = add_editor_notes(remove_skipped(lines, SKIPPED), EDITOR_NOTES)
    chunks = make_chunks(lines)
    sizes = [len(chunk.text) for chunk in chunks]
    print(f"{len(chunks)} chunks, average {sum(sizes) // len(sizes)} characters, "
          f"largest {max(sizes)}")
    PREVIEW_PATH.parent.mkdir(exist_ok=True)
    settings = load_settings()

    if args.dry_run:
        write_preview(chunks)
        # Zeros take the same space as real vectors, so this gives the real file size.
        trial = PREVIEW_PATH.with_name("index-size-check.json")
        save_index(trial, pdf_sha256, settings.embedding_model, chunks,
                   np.zeros((len(chunks), EMBEDDING_SIZE)))
        print(f"Index file would be about {trial.stat().st_size // 1024} KB")
        trial.unlink()
        print(f"Wrote {PREVIEW_PATH}. No API was called.")
        return

    try:
        embeddings = make_embeddings(settings)
    except RuntimeError as error:
        sys.exit(str(error))
    vectors = embed(chunks, embeddings)
    index_path = Path(settings.index_path)
    index_path.parent.mkdir(parents=True, exist_ok=True)
    save_index(index_path, pdf_sha256, settings.embedding_model, chunks, vectors)
    print(f"Wrote {index_path} ({index_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
