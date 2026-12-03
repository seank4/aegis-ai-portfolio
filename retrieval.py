"""Retrieve synthetic document IDs for an authenticated role."""

DOCUMENT_ROLES = {
    "employee-handbook": {"employee", "finance"},
    "budget-memo": {"finance"},
}


def retrieve_document_ids(role: str) -> list[str]:
    return [
        document_id
        for document_id, allowed_roles in DOCUMENT_ROLES.items()
        if role in allowed_roles
    ]
