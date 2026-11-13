
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.database import SessionLocal
from app.models import User, Role
from app.models.audit_log import AuditLog
from app.core.security import hash_password
from app.core.token import create_access_token


client = TestClient(app)


# --------------------------------------------------
# TEST ENVIRONMENT
# --------------------------------------------------

@pytest.fixture(autouse=True)
def set_test_jwt_environment(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-ntiro-audit-tests",
    )
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")


# --------------------------------------------------
# TEST DATA MANAGEMENT
# --------------------------------------------------

@pytest.fixture
def audit_context():
    context = {
        "emails": [],
        "audit_ids": [],
    }

    yield context

    with SessionLocal() as db:

        if context["audit_ids"]:
            db.query(AuditLog).filter(
                AuditLog.id.in_(context["audit_ids"])
            ).delete(synchronize_session=False)

            db.commit()

        for email in context["emails"]:
            user = db.scalar(
                select(User).where(User.email == email)
            )

            if user is not None:
                db.delete(user)

        db.commit()


def create_test_user(role_name, context):
    email = f"audit_test_{uuid4().hex}@example.com"

    with SessionLocal() as db:
        role = db.scalar(
            select(Role).where(Role.name == role_name)
        )

        assert role is not None, f"Role not found: {role_name}"

        user = User(
            full_name="Audit Integration Test User",
            email=email,
            password_hash=hash_password("TestPassword123"),
            role_id=role.id,
            email_verified=True,
            approval_status="not_required",
            account_status="active",
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        user_id = user.id

    context["emails"].append(email)

    token = create_access_token(user_id=user_id)

    return user_id, token


def create_audit_log(
    context,
    actor_id,
    target_user_id,
    action,
    created_at=None,
    old_values=None,
    new_values=None,
):
    with SessionLocal() as db:
        audit_record = AuditLog(
            actor_id=actor_id,
            action=action,
            target_user_id=target_user_id,
            old_values=old_values,
            new_values=new_values,
            created_at=created_at or datetime.now(timezone.utc),
        )

        db.add(audit_record)
        db.commit()
        db.refresh(audit_record)

        audit_id = audit_record.id

    context["audit_ids"].append(audit_id)

    return audit_id


def admin_headers(token):
    return {"Authorization": f"Bearer {token}"}


# --------------------------------------------------
# TEST 1: AUTHENTICATION
# --------------------------------------------------

def test_audit_logs_requires_authentication():
    response = client.get("/admin/audit-logs")

    assert response.status_code == 401


# --------------------------------------------------
# TEST 2: RBAC
# --------------------------------------------------

def test_student_cannot_access_audit_logs(audit_context):
    _, student_token = create_test_user(
        "Student",
        audit_context,
    )

    response = client.get(
        "/admin/audit-logs",
        headers=admin_headers(student_token),
    )

    assert response.status_code == 403


# --------------------------------------------------
# TEST 3: ADMIN ACCESS AND RESPONSE
# --------------------------------------------------

def test_admin_can_access_audit_logs(audit_context):
    admin_id, admin_token = create_test_user(
        "Administrator",
        audit_context,
    )

    target_id, _ = create_test_user(
        "Student",
        audit_context,
    )

    audit_id = create_audit_log(
        context=audit_context,
        actor_id=admin_id,
        target_user_id=target_id,
        action="USER_SUSPENDED",
        old_values={"account_status": "active"},
        new_values={"account_status": "suspended"},
    )

    response = client.get(
        "/admin/audit-logs?limit=100",
        headers=admin_headers(admin_token),
    )

    assert response.status_code == 200

    data = response.json()

    assert "total" in data
    assert "returned" in data
    assert "logs" in data

    assert data["returned"] == len(data["logs"])
    assert data["total"] >= 1

    matching_logs = [
        log for log in data["logs"]
        if log["id"] == audit_id
    ]

    assert len(matching_logs) == 1

    log = matching_logs[0]

    assert log["action"] == "USER_SUSPENDED"
    assert log["actor"]["id"] == admin_id
    assert log["target"]["id"] == target_id

    assert log["old_values"]["account_status"] == "active"
    assert log["new_values"]["account_status"] == "suspended"


# --------------------------------------------------
# TEST 4: PAGINATION AND SORTING
# --------------------------------------------------

def test_audit_logs_pagination_and_sorting(audit_context):
    admin_id, admin_token = create_test_user(
        "Administrator",
        audit_context,
    )

    target_id, _ = create_test_user(
        "Student",
        audit_context,
    )

    base_time = datetime(2099, 1, 1, tzinfo=timezone.utc)

    audit_ids = []

    for index in range(3):
        audit_id = create_audit_log(
            context=audit_context,
            actor_id=admin_id,
            target_user_id=target_id,
            action=f"TEST_AUDIT_{uuid4().hex[:12]}",
            created_at=base_time + timedelta(minutes=index),
        )

        audit_ids.append(audit_id)

    first_response = client.get(
        "/admin/audit-logs?offset=0&limit=2",
        headers=admin_headers(admin_token),
    )

    second_response = client.get(
        "/admin/audit-logs?offset=2&limit=2",
        headers=admin_headers(admin_token),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["returned"] == 2
    assert second_data["returned"] == 2

    first_ids = [
        log["id"] for log in first_data["logs"]
    ]

    second_ids = [
        log["id"] for log in second_data["logs"]
    ]

    assert set(first_ids).isdisjoint(set(second_ids))

    assert first_ids[0] == audit_ids[2]
    assert first_ids[1] == audit_ids[1]
    assert second_ids[0] == audit_ids[0]


# --------------------------------------------------
# TEST 5: SENSITIVE DATA SANITIZATION
# --------------------------------------------------

def test_audit_logs_sanitize_sensitive_values(audit_context):
    admin_id, admin_token = create_test_user(
        "Administrator",
        audit_context,
    )

    target_id, _ = create_test_user(
        "Student",
        audit_context,
    )

    audit_id = create_audit_log(
        context=audit_context,
        actor_id=admin_id,
        target_user_id=target_id,
        action="TEST_AUDIT_SANITIZATION",
        old_values={
            "account_status": "active",
            "password_hash": "secret-1",
            "Password": "secret-2",
            "api-key": "secret-3",
            "nested": {
                "clientSecret": "secret-4",
                "department": "Research",
            },
            "items": [
                {
                    "access_token": "secret-5",
                    "description": "Safe information",
                },
                {
                    "session_id": "secret-6",
                    "department": "Cybersecurity",
                },
            ],
        },
        new_values={
            "account_status": "suspended",
            "refreshToken": "secret-7",
            "private_key": "secret-8",
            "department": "Cybersecurity",
        },
    )

    response = client.get(
        "/admin/audit-logs?limit=100",
        headers=admin_headers(admin_token),
    )

    assert response.status_code == 200

    matching_logs = [
        log for log in response.json()["logs"]
        if log["id"] == audit_id
    ]

    assert len(matching_logs) == 1

    log = matching_logs[0]

    old_values = log["old_values"]
    new_values = log["new_values"]

    assert old_values["account_status"] == "active"
    assert old_values["nested"]["department"] == "Research"
    assert old_values["items"][0]["description"] == "Safe information"

    assert new_values["account_status"] == "suspended"
    assert new_values["department"] == "Cybersecurity"

    serialized = str(log).lower()

    sensitive_values = [
        "secret-1",
        "secret-2",
        "secret-3",
        "secret-4",
        "secret-5",
        "secret-6",
        "secret-7",
        "secret-8",
        "password_hash",
        "clientsecret",
        "access_token",
        "refreshtoken",
        "private_key",
    ]

    for sensitive_value in sensitive_values:
        assert sensitive_value not in serialized


# --------------------------------------------------
# TEST 6: AUDIT HISTORY SURVIVES USER DELETION
# --------------------------------------------------

def test_audit_record_survives_actor_and_target_deletion(
    audit_context,
):
    admin_id, admin_token = create_test_user(
        "Administrator",
        audit_context,
    )

    actor_id, _ = create_test_user(
        "Student",
        audit_context,
    )

    target_id, _ = create_test_user(
        "Student",
        audit_context,
    )

    audit_id = create_audit_log(
        context=audit_context,
        actor_id=actor_id,
        target_user_id=target_id,
        action="TEST_USER_DELETION",
    )

    with SessionLocal() as db:
        actor = db.get(User, actor_id)
        target = db.get(User, target_id)

        db.delete(actor)
        db.delete(target)
        db.commit()

    response = client.get(
        "/admin/audit-logs?limit=100",
        headers=admin_headers(admin_token),
    )

    assert response.status_code == 200

    logs = response.json()["logs"]

    matching_logs = [
        log for log in logs
        if log["id"] == audit_id
    ]

    assert len(matching_logs) == 1

    log = matching_logs[0]

    assert log["action"] == "TEST_USER_DELETION"
    assert log["actor"] is None
    assert log["target"] is None
