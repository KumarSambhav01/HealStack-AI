"""Add incident_type and resolved_at to incidents.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "incidents",
        sa.Column(
            "incident_type",
            sa.String(50),
            nullable=False,
            server_default="MANUAL"
        )
    )
    op.add_column(
        "incidents",
        sa.Column("resolved_at", sa.DateTime(timezone=True))
    )
    op.create_index(
        "ix_incidents_incident_type", "incidents", ["incident_type"]
    )

    # Until now the type was only written inside the title.
    for incident_type in ("CPU", "MEMORY", "DISK"):
        op.execute(
            "UPDATE incidents "
            f"SET incident_type = '{incident_type}' "
            f"WHERE title = '{incident_type} Usage Critical'"
        )


def downgrade():
    op.drop_index("ix_incidents_incident_type", "incidents")
    op.drop_column("incidents", "resolved_at")
    op.drop_column("incidents", "incident_type")
