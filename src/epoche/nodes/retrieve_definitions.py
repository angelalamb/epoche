"""retrieve_definitions node: fetches the governing procedure once, before assessment.

Runs once per complaint, ahead of the extract_elements/investigate loop -- not
inside it. The query is fixed, not case-specific (BUILD_PLAN.md Sec 5: this
node always needs the same governing documents, unlike retrieve_procedure's
per-case query later in the graph), so re-running it on every loop iteration
would return the same result at the cost of a wasted embedding call.

Writes definition_docs, kept separate from retrieved_docs: the latter is what
the decide node cites in its rationale, not what extract_elements assessed
against, and the two nodes run at different points in the graph.
"""

import logging

from epoche.kb.ingest import get_store
from epoche.state import ComplaintState

logger = logging.getLogger(__name__)

# Fixed, not built from case-specific state: this node always needs the same
# governing documents. k is set above the default RETRIEVAL_TOP_K to make it
# more likely both SOP-001 and SOP-002 land in the result set.
PROCEDURE_QUERY = (
    "reportability determination criteria A through F: death, serious injury, "
    "causation, malfunction, recurrence prong, remedial action -- status "
    "established, excluded, unresolved, or not assessed"
)
PROCEDURE_RETRIEVAL_K = 4


def retrieve_definitions(state: ComplaintState) -> dict:
    """Retrieve the KB documents extract_elements needs to assess criteria A-F."""
    logger.debug("retrieve_definitions enter complaint_id=%s", state.get("complaint_id"))

    results = get_store().similarity_search(PROCEDURE_QUERY, k=PROCEDURE_RETRIEVAL_K)
    doc_ids = [doc.metadata["doc_id"] for doc in results]

    logger.info(
        "retrieve_definitions complaint_id=%s doc_ids=%s", state.get("complaint_id"), doc_ids
    )
    return {"definition_docs": doc_ids}
