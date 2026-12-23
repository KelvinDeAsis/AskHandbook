"""The index file: handbook chunks, their pages and their embeddings."""

import base64
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from app.config import Settings


@dataclass(frozen=True)
class Chunk:
    id: str
    heading: str
    text: str
    pages: list[dict[str, int]]  # [{"printed_page": 1, "pdf_page": 11}]


def save_index(path, pdf_sha256: str, embedding_model: str, chunks: list[Chunk], vectors) -> None:
    vectors = np.asarray(vectors, dtype="<f2")  # float16 keeps the file small
    index = {
        "pdf_sha256": pdf_sha256,
        "embedding_model": embedding_model,
        "vector_size": vectors.shape[1],
        "chunks": [asdict(chunk) for chunk in chunks],
        "vectors": base64.b64encode(vectors.tobytes()).decode("ascii"),
    }
    Path(path).write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")


def load_store(settings: Settings, embeddings: Embeddings) -> InMemoryVectorStore:
    """Fill LangChain's in-memory store from the file, without embedding the handbook again."""
    path = Path(settings.index_path)
    if not path.is_file():
        raise RuntimeError(f"No index at {path}. Build it with scripts/build_index.py.")
    index = json.loads(path.read_text(encoding="utf-8"))
    if index["pdf_sha256"] != settings.handbook_sha256:
        raise RuntimeError("The index was built from another PDF. Rebuild it from the handbook.")
    if index["embedding_model"] != settings.embedding_model:
        raise RuntimeError(
            f"The index was built with {index['embedding_model']}, but the app is set to "
            f"{settings.embedding_model}. Rebuild the index or change EMBEDDING_MODEL."
        )
    vectors = np.frombuffer(base64.b64decode(index["vectors"]), dtype="<f2").astype("float32")
    vectors = vectors.reshape(len(index["chunks"]), index["vector_size"])

    store = InMemoryVectorStore(embeddings)
    # add_documents() would call the embedding model, so put the saved vectors in directly.
    for chunk, vector in zip(index["chunks"], vectors, strict=True):
        store.store[chunk["id"]] = {
            "id": chunk["id"],
            "vector": vector,
            "text": chunk["text"],
            "metadata": {"heading": chunk["heading"], "pages": chunk["pages"]},
        }
    return store
