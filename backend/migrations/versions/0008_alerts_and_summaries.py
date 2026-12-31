"""Add alerts and AI summaries.

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa


revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _now_column(name):
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now()
    )


def upgrade():
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "incident_id",
            sa.Integer(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            nullable=False
        ),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        _now_column("next_attempt_at"),
        sa.Column("error", sa.Text()),
        _now_column("created_at"),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "channel IN ('TELEGRAM', 'EMAIL')", name="ck_alerts_channel"
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED')", name="ck_alerts_status"
        ),
    )
    op.create_index(
        "ix_alerts_pending",
        "alerts",
        ["next_attempt_at"],
        postgresql_where=sa.text("status = 'PENDING'")
    )
    op.create_table(
        "incident_summaries",
        sa.Column(
            "incident_id",
            sa.Integer(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            primary_key=True
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        _now_column("created_at"),
    )


def downgrade():
    op.drop_table("incident_summaries")
    op.drop_table("alerts")
