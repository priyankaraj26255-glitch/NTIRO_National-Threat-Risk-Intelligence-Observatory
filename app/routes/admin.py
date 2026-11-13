
import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session, aliased

from app.database_dependency import get_db
from app.core.dependencies import require_admin

from app.models.user import User
from app.models.role import Role
from app.models.audit_log import AuditLog

from app.schemas.user import (
    AdminUserResponse,
    AdminUserDetailResponse,
    AdminUserListResponse,
    AccountStatusResponse,
)

from app.schemas.audit_log import AuditLogListResponse

from app.services.approval_service import (
    get_pending_professionals,
    approve_professional,
    reject_professional,
)

from app.services.User_Manag_service import (
    list_users,
    get_user_details,
    suspend_user,
    reactivate_user,
    disable_user,
)


router = APIRouter(prefix="/admin", tags=["Administrator"])


# =========================================================
# SERIALIZATION HELPERS
# =========================================================

def _get_role_name(db: Session, user: User) -> str:
    """Fetch role name using the user's role_id."""

    role = db.get(Role, user.role_id)

    if role is None:
        return "Unavailable"

    return role.name


def _serialize_admin_user(db: Session, user: User) -> dict:
    """Return safe user information without sensitive credentials."""

    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role_id": user.role_id,
        "role": _get_role_name(db, user),
        "email_verified": user.email_verified,
        "approval_status": user.approval_status,
        "account_status": user.account_status,
        "created_at": user.created_at,
    }


def _serialize_admin_user_detail(
    db: Session,
    user: User,
) -> dict:
    """Return user details including approval information."""

    data = _serialize_admin_user(db, user)
    data["approved_by"] = user.approved_by
    data["approved_at"] = user.approved_at

    return data


def _raise_service_error(exc: ValueError):
    """Convert service errors into appropriate HTTP responses."""

    if str(exc) == "User not found.":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=str(exc),
    )


# =========================================================
# PROFESSIONAL APPROVAL MANAGEMENT
# =========================================================

@router.get("/pending-professionals")
def admin_pending_professionals(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    results = get_pending_professionals(db)

    users = []

    for user in results:
        users.append({
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": _get_role_name(db, user),
            "email_verified": user.email_verified,
            "approval_status": user.approval_status,
            "created_at": user.created_at,
        })

    return {
        "total_pending": len(users),
        "users": users,
    }


@router.post("/users/{user_id}/approve")
def admin_approve_professional(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = approve_professional(
            db=db,
            user_id=user_id,
            admin_id=current_admin.id,
        )

        return {
            "message": "Professional user approved successfully.",
            "user_id": user.id,
            "approval_status": user.approval_status,
            "approved_by": user.approved_by,
            "approved_at": user.approved_at,
        }

    except ValueError as exc:
        _raise_service_error(exc)


@router.post("/users/{user_id}/reject")
def admin_reject_professional(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = reject_professional(
            db=db,
            user_id=user_id,
            admin_id=current_admin.id,
        )

        return {
            "message": "Professional user rejected successfully.",
            "user_id": user.id,
            "approval_status": user.approval_status,
            "approved_by": user.approved_by,
            "approved_at": user.approved_at,
        }

    except ValueError as exc:
        _raise_service_error(exc)


# =========================================================
# USER MANAGEMENT
# =========================================================

@router.get(
    "/users",
    response_model=AdminUserListResponse,
)
def admin_list_users(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    results = list_users(
        db=db,
        offset=offset,
        limit=limit,
    )

    users = [
        _serialize_admin_user(db, user)
        for user in results
    ]

    return {
        "offset": offset,
        "limit": limit,
        "returned": len(users),
        "users": users,
    }


@router.get(
    "/users/{user_id}",
    response_model=AdminUserDetailResponse,
)
def admin_get_user_details(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = get_user_details(
            db=db,
            user_id=user_id,
        )

        return _serialize_admin_user_detail(db, user)

    except ValueError as exc:
        _raise_service_error(exc)


@router.post(
    "/users/{user_id}/suspend",
    response_model=AccountStatusResponse,
)
def admin_suspend_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = suspend_user(
            db=db,
            user_id=user_id,
            admin_id=current_admin.id,
        )

        return {
            "message": "User suspended successfully.",
            "user_id": user.id,
            "account_status": user.account_status,
        }

    except ValueError as exc:
        _raise_service_error(exc)


@router.post(
    "/users/{user_id}/reactivate",
    response_model=AccountStatusResponse,
)
def admin_reactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = reactivate_user(
            db=db,
            user_id=user_id,
            admin_id=current_admin.id,
        )

        return {
            "message": "User reactivated successfully.",
            "user_id": user.id,
            "account_status": user.account_status,
        }

    except ValueError as exc:
        _raise_service_error(exc)


@router.post(
    "/users/{user_id}/disable",
    response_model=AccountStatusResponse,
)
def admin_disable_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    try:
        user = disable_user(
            db=db,
            user_id=user_id,
            admin_id=current_admin.id,
        )

        return {
            "message": "User disabled successfully.",
            "user_id": user.id,
            "account_status": user.account_status,
        }

    except ValueError as exc:
        _raise_service_error(exc)


# =========================================================
# AUDIT LOG SECURITY
# =========================================================

SENSITIVE_AUDIT_KEYS = {
    "password",
    "passwd",
    "pwd",
    "passwordhash",
    "token",
    "accesstoken",
    "refreshtoken",
    "idtoken",
    "verificationtoken",
    "emailverificationtoken",
    "secret",
    "secretkey",
    "clientsecret",
    "apikey",
    "authorization",
    "cookie",
    "setcookie",
    "credential",
    "credentials",
    "privatekey",
    "publickey",
    "jwt",
    "bearer",
    "sessionid",
    "sessiontoken",
    "otp",
}


def _is_sensitive_audit_key(key: object) -> bool:
    """Normalize keys before checking for sensitive information."""

    normalized_key = re.sub(
        r"[^a-z0-9]",
        "",
        str(key).lower(),
    )

    if not normalized_key:
        return False

    return any(
        sensitive in normalized_key
        for sensitive in SENSITIVE_AUDIT_KEYS
    )


def _sanitize_audit_values(value):
    """Recursively remove sensitive fields from audit snapshots."""

    if isinstance(value, dict):
        safe_values = {}

        for key, item in value.items():
            if _is_sensitive_audit_key(key):
                continue

            safe_values[key] = _sanitize_audit_values(item)

        return safe_values

    if isinstance(value, list):
        return [
            _sanitize_audit_values(item)
            for item in value
        ]

    return value


# =========================================================
# AUDIT LOG HISTORY
# =========================================================

@router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
)
def admin_list_audit_logs(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
):
    ActorUser = aliased(User)
    TargetUser = aliased(User)

    # Total audit records
    total = db.scalar(
        select(func.count(AuditLog.id))
    ) or 0

    # Fetch paginated audit records
    rows = db.execute(
        select(
            AuditLog,
            ActorUser,
            TargetUser,
        )
        .outerjoin(
            ActorUser,
            AuditLog.actor_id == ActorUser.id,
        )
        .outerjoin(
            TargetUser,
            AuditLog.target_user_id == TargetUser.id,
        )
        .order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    logs = []

    for audit, actor, target in rows:
        logs.append({
            "id": audit.id,

            "actor": (
                {
                    "id": actor.id,
                    "full_name": actor.full_name,
                    "email": actor.email,
                }
                if actor is not None
                else None
            ),

            "action": audit.action,

            "target": (
                {
                    "id": target.id,
                    "full_name": target.full_name,
                    "email": target.email,
                }
                if target is not None
                else None
            ),

            "old_values": _sanitize_audit_values(
                audit.old_values
            ),

            "new_values": _sanitize_audit_values(
                audit.new_values
            ),

            "created_at": audit.created_at,
        })

    return {
        "offset": offset,
        "limit": limit,
        "returned": len(logs),
        "total": total,
        "logs": logs,
    }
