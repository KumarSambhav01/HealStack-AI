"""Add the healing_actions table.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

UNFINISHED = sa.text("status IN ('PENDING', 'RUNNING')")


def upgrade():
    op.create_table(
        "healing_actions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "incident_id",
            sa.Integer(),
            sa.ForeignKey("incidents.id", ondelete="RESTRICT"),
            nullable=False
        ),
        sa.Column("action_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("verification_status", sa.String(20), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("logs", sa.Text(), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "action_type IN "
            "('clear_temp_files', 'restart_monitor', 'restart_service')",
            name="ck_healing_actions_action_type"
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')",
            name="ck_healing_actions_status"
        ),
        sa.CheckConstraint(
            "verification_status IN "
            "('PENDING', 'RECOVERED', 'NOT_RECOVERED', 'SKIPPED')",
            name="ck_healing_actions_verification_status"
        ),
    )
    op.create_index(
        "ix_healing_actions_incident_id", "healing_actions", ["incident_id"]
    )
    op.create_index(
        "uq_healing_actions_unfinished_incident",
        "healing_actions",
        ["incident_id"],
        unique=True,
        postgresql_where=UNFINISHED
    )
    op.create_index(
        "uq_healing_actions_unfinished_action",
        "healing_actions",
        ["action_type"],
        unique=True,
        postgresql_where=UNFINISHED
    )


def downgrade():
    op.drop_table("healing_actions")
