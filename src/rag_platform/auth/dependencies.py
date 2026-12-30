"""Authorization helpers for enforcing tenant and document-level ACLs."""

from rag_platform.core.exceptions import AuthorizationError
from rag_platform.db.models import Document, User


def ensure_document_access(user: User, document: Document, *, write: bool = False) -> None:
    """Enforce tenant isolation and document ownership/visibility rules.

    - Users can never access documents from another tenant.
    - For reads: owners, tenant admins, and anyone in the tenant for "tenant"-visible docs.
    - For writes (delete/reindex): only the document owner or a tenant admin.
    """
    if document.tenant_id != user.tenant_id:
        raise AuthorizationError("Access denied: document belongs to another tenant.")

    if user.role == "admin" or document.owner_id == user.id:
        return

    if not write and document.visibility == "tenant":
        return

    raise AuthorizationError("Access denied: you do not have permission for this document.")
