"""Answer supported questions using only documents the role can access."""

from retrieval import retrieve_document_ids


DOCUMENT_TEXT = {
    "employee-handbook": "The handbook is reviewed every January.",
    "budget-memo": "The finance team plans a synthetic budget of 42 credits.",
}
QUESTION = "What can you tell me about the available documents?"
BUDGET_QUESTION = "What does the budget memo say?"
QUESTION_DOCUMENTS = {QUESTION: tuple(DOCUMENT_TEXT), BUDGET_QUESTION: ("budget-memo",)}
NO_DOCUMENTS = "No documents are available for this role."


def answer_question(role: str, question: str) -> str:
    """Return an extractive answer for a supported question."""
    target = next(
        (documents for prompt, documents in QUESTION_DOCUMENTS.items()
         if prompt.casefold() == question.strip().casefold()), None
    )
    if target is None:
        return "This demo answers questions about the available documents and the budget memo."
    excerpts = [
        DOCUMENT_TEXT[document_id] for document_id in retrieve_document_ids(role)
        if document_id in target
    ]
    return " ".join(excerpts) if excerpts else NO_DOCUMENTS
