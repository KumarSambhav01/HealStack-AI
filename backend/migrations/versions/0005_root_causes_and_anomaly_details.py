"""Add root causes, and link each anomaly to its reading.

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa


revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "root_causes",
        sa.Column(
            "incident_id",
            sa.Integer(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            primary_key=True
        ),
        sa.Column("cause", sa.Text(), nullable=False),
        sa.Column("confidence", sa.String(10), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "confidence IN ('HIGH', 'MEDIUM', 'LOW')",
            name="ck_root_causes_confidence"
        ),
    )

    # Both stay empty for anomalies from before this change.
    op.add_column("anomalies", sa.Column("metric_id", sa.Integer()))
    op.add_column("anomalies", sa.Column("typical_value", sa.Float()))
    op.create_foreign_key(
        "fk_anomalies_metric_id",
        "anomalies",
        "monitoring_metrics",
        ["metric_id"],
        ["id"],
        ondelete="CASCADE"
    )
    # A reading can be an anomaly only once.
    op.create_index(
        "uq_anomalies_metric_id", "anomalies", ["metric_id"], unique=True
    )


def downgrade():
    op.drop_index("uq_anomalies_metric_id", "anomalies")
    op.drop_constraint("fk_anomalies_metric_id", "anomalies")
    op.drop_column("anomalies", "typical_value")
    op.drop_column("anomalies", "metric_id")
    op.drop_table("root_causes")
