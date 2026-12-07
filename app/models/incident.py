
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Incident(Base):
    __tablename__ = "incidents"

    __table_args__ = (
        ForeignKeyConstraint(
            ["district_id", "state_id"],
            ["districts.id", "districts.state_id"],
            name="fk_incident_district_state",
        ),
        CheckConstraint(
            "district_id IS NULL OR state_id IS NOT NULL",
            name="ck_incident_district_requires_state",
        ),
        CheckConstraint(
            "validation_status IN "
            "('pending_review', 'under_review', 'validated', "
            "'rejected', 'needs_more_information')",
            name="ck_incident_validation_status",
        ),
        CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude IS NOT NULL AND longitude IS NOT NULL)",
            name="ck_incident_coordinates_together",
        ),
        CheckConstraint(
            "latitude IS NULL OR latitude BETWEEN -90 AND 90",
            name="ck_incident_latitude_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR longitude BETWEEN -180 AND 180",
            name="ck_incident_longitude_range",
        ),
        UniqueConstraint(
            "incident_number",
            name="uq_incidents_incident_number",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    incident_number: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    category_id: Mapped[int] = mapped_column(
        ForeignKey("incident_categories.id"),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    incident_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    state_id: Mapped[int | None] = mapped_column(
        ForeignKey("states.id"),
        nullable=True,
    )

    district_id: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    latitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    longitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    validation_status: Mapped[str] = mapped_column(
        String(30),
        default="pending_review",
        server_default=text("'pending_review'"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
