"""retrieve_procedure node: fetches the KB documents relevant to the decide node.

No LLM call -- similarity search against the Chroma index built by
epoche.kb.ingest. Query text is built from the current element statuses, not
free-form, so retrieval stays deterministic given the same elements.
"""

import logging

from langchain_chroma import Chroma
from langchain_community.embeddings import FastEmbedEmbeddings

from epoche.config import CHROMA_DIR, RETRIEVAL_TOP_K
from epoche.kb.ingest import COLLECTION_NAME, EMBEDDING_MODEL
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

_store: Chroma | None = None


def _get_store() -> Chroma:
    global _store
    if _store is None:
        embeddings = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)
        _store = Chroma(
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
            persist_directory=str(CHROMA_DIR),
        )
    return _store


def _build_query(state: ComplaintState) -> str:
    lines = [f"{name}: {a['status']} ({a['evidence']})" for name, a in state["elements"].items()]
    return "Reportability determination for:\n" + "\n".join(lines)


def retrieve_procedure(state: ComplaintState) -> dict:
    """Retrieve the top-k KB documents most relevant to the current element statuses."""
    logger.debug("retrieve_procedure enter complaint_id=%s", state.get("complaint_id"))

    query = _build_query(state)
    results = _get_store().similarity_search(query, k=RETRIEVAL_TOP_K)
    doc_ids = [doc.metadata["doc_id"] for doc in results]

    logger.info("retrieve_procedure complaint_id=%s doc_ids=%s", state.get("complaint_id"), doc_ids)
    return {"retrieved_docs": doc_ids}
