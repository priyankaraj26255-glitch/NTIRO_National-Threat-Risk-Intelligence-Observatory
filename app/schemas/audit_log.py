
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr


class AuditUserResponse(BaseModel):
    """Safe user information attached to an audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr


class AuditLogResponse(BaseModel):
    """Single audit event with safe actor and target details."""

    id: int
    actor: AuditUserResponse | None
    action: str
    target: AuditUserResponse | None
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """Paginated audit event listing."""

    offset: int
    limit: int
    returned: int
    total: int
    logs: list[AuditLogResponse]
