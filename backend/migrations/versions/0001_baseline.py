"""Baseline: the three tables from Phases 1-8.

Databases created before migrations existed already have these tables,
so each one is created only when it is missing.

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    existing = sa.inspect(op.get_bind()).get_table_names()

    if "incidents" not in existing:
        op.create_table(
            "incidents",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text()),
            sa.Column("severity", sa.String(50), nullable=False),
            sa.Column("status", sa.String(50), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now()
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now()
            ),
        )
        op.create_index("ix_incidents_id", "incidents", ["id"])

    if "monitoring_metrics" not in existing:
        op.create_table(
            "monitoring_metrics",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("cpu_usage", sa.Float(), nullable=False),
            sa.Column("memory_usage", sa.Float(), nullable=False),
            sa.Column("disk_usage", sa.Float(), nullable=False),
            sa.Column("created_at", sa.DateTime()),
        )
        op.create_index(
            "ix_monitoring_metrics_id", "monitoring_metrics", ["id"]
        )

    if "anomalies" not in existing:
        op.create_table(
            "anomalies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("metric_type", sa.String(), nullable=False),
            sa.Column("metric_value", sa.Float(), nullable=False),
            sa.Column("anomaly_score", sa.Float(), nullable=False),
            sa.Column("status", sa.String()),
            sa.Column("created_at", sa.DateTime()),
        )
        op.create_index("ix_anomalies_id", "anomalies", ["id"])


def downgrade():
    raise NotImplementedError(
        "The baseline is not reversible: it would delete all project data."
    )
