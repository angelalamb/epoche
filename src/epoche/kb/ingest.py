"""Builds the Chroma index over the KB: one chunk per document, no splitter.

Whole-SOP retrieval is the correct design for short, self-contained procedural
documents (BUILD_PLAN.md Sec 11 fallback ladder, rung 1) -- chunking would
split a procedure mid-clause and destroy the thing being retrieved.

Run via: uv run python -m epoche.kb.ingest
"""

import logging
import re

from langchain_chroma import Chroma
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_core.documents import Document

from epoche.config import CHROMA_DIR, KB_DIR, configure_logging, ensure_data_dirs

logger = logging.getLogger(__name__)

COLLECTION_NAME = "epoche_kb"
EMBEDDING_MODEL = "BAAI/bge-base-en-v1.5"

# Matches "### Related documents" through its trailing "---" separator,
# inclusive. Non-greedy so it stops at the first standalone "---" line, never
# a later one; table row separators ("|---|---|") never match "^---$" alone.
_RELATED_DOCUMENTS_PATTERN = re.compile(
    r"^### Related documents\n.*?^---\n\n?", re.MULTILINE | re.DOTALL
)

_store: Chroma | None = None


def _strip_related_documents(text: str) -> str:
    """Remove the Related Documents section before embedding, source files untouched.

    BUILD_PLAN.md Sec 11: the section is near-identical boilerplate repeated
    across the corpus and can pull the wrong document into top-k when a query
    matches the boilerplate rather than the substance. This transforms only
    what gets embedded and stored in Chroma -- the KB files on disk, and
    anything a human reads there, are never modified.
    """
    return _RELATED_DOCUMENTS_PATTERN.sub("", text, count=1)


def _load_kb_documents() -> list[Document]:
    """One Document per KB markdown file; doc_id is the filename stem (e.g. SOP-001)."""
    docs = []
    for path in sorted(KB_DIR.glob("*.md")):
        doc_id = path.stem.split("_", 1)[0]
        metadata = {"doc_id": doc_id, "source": path.name}
        text = _strip_related_documents(path.read_text())
        docs.append(Document(page_content=text, metadata=metadata))
    return docs


def get_store() -> Chroma:
    """Open the persisted KB index, cached process-wide. Shared by every KB-querying node."""
    global _store
    if _store is None:
        embeddings = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)
        _store = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(CHROMA_DIR),
        )
    return _store


def fetch_kb_texts(doc_ids: list[str]) -> str:
    """Fetch full text for known doc ids. Shared by every node that cites specific KB docs."""
    if not doc_ids:
        return "(no documents retrieved)"
    fetched = get_store().get(ids=doc_ids)
    pairs = zip(fetched["ids"], fetched["documents"], strict=True)
    return "\n\n---\n\n".join(f"[{doc_id}]\n{text}" for doc_id, text in pairs)


def build_index() -> Chroma:
    """Embed and persist all KB documents as document-level chunks."""
    ensure_data_dirs()
    documents = _load_kb_documents()
    if not documents:
        logger.warning("no KB documents found in %s", KB_DIR)

    store = get_store()
    existing_ids = store.get()["ids"]
    if existing_ids:
        store.delete(ids=existing_ids)

    ids = [doc.metadata["doc_id"] for doc in documents]
    store.add_documents(documents, ids=ids)
    logger.info("indexed %d KB documents into %s", len(documents), CHROMA_DIR)
    return store


if __name__ == "__main__":
    configure_logging()
    build_index()
