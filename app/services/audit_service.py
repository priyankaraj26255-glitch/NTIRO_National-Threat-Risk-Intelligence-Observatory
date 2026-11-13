
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


AUDIT_ACTIONS = {
    "PROFESSIONAL_APPROVED",
    "PROFESSIONAL_REJECTED",
    "USER_SUSPENDED",
    "USER_REACTIVATED",
    "USER_DISABLED",
}


def record_audit_event(
    db: Session,
    actor_id: int,
    action: str,
    target_user_id: int,
    old_values: dict[str, Any] | None = None,
    new_values: dict[str, Any] | None = None,
) -> AuditLog:
    """
    Add an audit event to the current database transaction.

    This function does not commit. The calling business
    service owns the transaction.
    """

    if action not in AUDIT_ACTIONS:
        raise ValueError("Unsupported audit action.")

    audit_record = AuditLog(
        actor_id=actor_id,
        action=action,
        target_user_id=target_user_id,
        old_values=old_values,
        new_values=new_values,
    )

    db.add(audit_record)

    # Send the INSERT to the database without committing.
    # Any database error can still be rolled back by the caller.
    db.flush()

    return audit_record
