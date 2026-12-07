
"""enhance crime incidents

Revision ID: 4dc00c269233
Revises: f1200a34dcd0
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4dc00c269233"
down_revision: Union[str, Sequence[str], None] = "f1200a34dcd0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new columns.
    # incident_number is temporarily nullable for existing records.

    op.add_column(
        "incidents",
        sa.Column("incident_number", sa.String(40), nullable=True),
    )

    op.add_column(
        "incidents",
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.add_column(
        "incidents",
        sa.Column("latitude", sa.Float(), nullable=True),
    )

    op.add_column(
        "incidents",
        sa.Column("longitude", sa.Float(), nullable=True),
    )

    op.add_column(
        "incidents",
        sa.Column("created_by_id", sa.Integer(), nullable=True),
    )

    # 2. Backfill existing incidents with stable reference numbers.

    op.execute(
        """
        UPDATE incidents
        SET incident_number = 'NTIRO-' || id::text
        WHERE incident_number IS NULL
        """
    )

    # 3. Enforce required and unique incident numbers.

    op.alter_column(
        "incidents",
        "incident_number",
        existing_type=sa.String(40),
        nullable=False,
    )

    op.create_unique_constraint(
        "uq_incidents_incident_number",
        "incidents",
        ["incident_number"],
    )

    # 4. Add creator foreign key and index.

    op.create_foreign_key(
        "fk_incidents_created_by_id_users",
        "incidents",
        "users",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_index(
        "ix_incidents_created_by_id",
        "incidents",
        ["created_by_id"],
        unique=False,
    )

    # 5. Add geographic coordinate constraints.

    op.create_check_constraint(
        "ck_incident_coordinates_together",
        "incidents",
        """
        (latitude IS NULL AND longitude IS NULL)
        OR
        (latitude IS NOT NULL AND longitude IS NOT NULL)
        """,
    )

    op.create_check_constraint(
        "ck_incident_latitude_range",
        "incidents",
        "latitude IS NULL OR latitude BETWEEN -90 AND 90",
    )

    op.create_check_constraint(
        "ck_incident_longitude_range",
        "incidents",
        "longitude IS NULL OR longitude BETWEEN -180 AND 180",
    )


def downgrade() -> None:
    # Remove geographic constraints.

    op.drop_constraint(
        "ck_incident_longitude_range",
        "incidents",
        type_="check",
    )

    op.drop_constraint(
        "ck_incident_latitude_range",
        "incidents",
        type_="check",
    )

    op.drop_constraint(
        "ck_incident_coordinates_together",
        "incidents",
        type_="check",
    )

    # Remove creator index and foreign key.

    op.drop_index(
        "ix_incidents_created_by_id",
        table_name="incidents",
    )

    op.drop_constraint(
        "fk_incidents_created_by_id_users",
        "incidents",
        type_="foreignkey",
    )

    # Remove incident number constraint.

    op.drop_constraint(
        "uq_incidents_incident_number",
        "incidents",
        type_="unique",
    )

    # Remove new columns.

    op.drop_column("incidents", "created_by_id")
    op.drop_column("incidents", "longitude")
    op.drop_column("incidents", "latitude")
    op.drop_column("incidents", "description")
    op.drop_column("incidents", "incident_number")
