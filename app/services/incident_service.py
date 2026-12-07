
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Incident, IncidentCategory, State, District


def _validate_category(db: Session, category_id: int) -> None:
    category = db.scalar(
        select(IncidentCategory).where(
            IncidentCategory.id == category_id,
            IncidentCategory.is_active.is_(True),
        )
    )

    if category is None:
        raise ValueError("Invalid or inactive incident category.")


def _validate_location(
    db: Session,
    state_id: int | None,
    district_id: int | None,
) -> None:
    if district_id is not None and state_id is None:
        raise ValueError("A state is required when a district is provided.")

    if state_id is not None and db.get(State, state_id) is None:
        raise ValueError("Invalid state.")

    if district_id is not None:
        district = db.scalar(
            select(District).where(
                District.id == district_id,
                District.state_id == state_id,
            )
        )

        if district is None:
            raise ValueError("District does not belong to the selected state.")


def _validate_coordinates(
    latitude: float | None,
    longitude: float | None,
) -> None:
    if (latitude is None) != (longitude is None):
        raise ValueError("Latitude and longitude must be provided together.")


def get_incident_by_id(
    db: Session,
    incident_id: int,
) -> Incident:
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise ValueError("Incident not found.")

    return incident


def list_incidents(
    db: Session,
    offset: int = 0,
    limit: int = 50,
    category_id: int | None = None,
    state_id: int | None = None,
    district_id: int | None = None,
    validation_status: str | None = None,
) -> tuple[list[Incident], int]:

    filters = []

    if category_id is not None:
        filters.append(Incident.category_id == category_id)

    if state_id is not None:
        filters.append(Incident.state_id == state_id)

    if district_id is not None:
        filters.append(Incident.district_id == district_id)

    if validation_status is not None:
        filters.append(Incident.validation_status == validation_status)

    total = db.scalar(
        select(func.count(Incident.id)).where(*filters)
    ) or 0

    incidents = db.scalars(
        select(Incident)
        .where(*filters)
        .order_by(Incident.created_at.desc(), Incident.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return list(incidents), total


def create_incident(
    db: Session,
    incident_data,
    created_by_id: int,
) -> Incident:

    _validate_category(db, incident_data.category_id)

    _validate_location(
        db,
        incident_data.state_id,
        incident_data.district_id,
    )

    _validate_coordinates(
        incident_data.latitude,
        incident_data.longitude,
    )

    incident = Incident(
        incident_number=f"NTIRO-{uuid4().hex.upper()}",
        category_id=incident_data.category_id,
        description=incident_data.description,
        incident_date=incident_data.incident_date,
        state_id=incident_data.state_id,
        district_id=incident_data.district_id,
        latitude=incident_data.latitude,
        longitude=incident_data.longitude,
        created_by_id=created_by_id,
        validation_status="pending_review",
    )

    try:
        db.add(incident)
        db.commit()
        db.refresh(incident)
        return incident

    except Exception:
        db.rollback()
        raise


def update_incident(
    db: Session,
    incident_id: int,
    incident_data,
) -> Incident:

    incident = get_incident_by_id(db, incident_id)

    changes = incident_data.model_dump(exclude_unset=True)

    if not changes:
        raise ValueError("No update fields were provided.")

    if "category_id" in changes:
        if changes["category_id"] is None:
            raise ValueError("Category cannot be null.")

        _validate_category(db, changes["category_id"])

    new_state_id = changes.get("state_id", incident.state_id)
    new_district_id = changes.get("district_id", incident.district_id)

    _validate_location(
        db,
        new_state_id,
        new_district_id,
    )

    new_latitude = changes.get("latitude", incident.latitude)
    new_longitude = changes.get("longitude", incident.longitude)

    _validate_coordinates(new_latitude, new_longitude)

    allowed_fields = {
        "category_id",
        "description",
        "incident_date",
        "state_id",
        "district_id",
        "latitude",
        "longitude",
    }

    try:
        for field, value in changes.items():
            if field not in allowed_fields:
                raise ValueError(f"Unsupported update field: {field}")

            setattr(incident, field, value)

        db.commit()
        db.refresh(incident)
        return incident

    except Exception:
        db.rollback()
        raise
