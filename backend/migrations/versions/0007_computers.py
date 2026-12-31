"""Add computers. Everything recorded so far belongs to the local one.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa


revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "computers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False, unique=True),
        sa.Column("token_hash", sa.String(64), unique=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now()
        ),
    )
    # The first row of a new table gets id 1.
    op.execute("INSERT INTO computers (name) VALUES ('This computer')")

    for table in ("monitoring_metrics", "incidents"):
        op.add_column(
            table,
            sa.Column(
                "computer_id",
                sa.Integer(),
                nullable=False,
                server_default="1"
            )
        )
        op.create_foreign_key(
            f"fk_{table}_computer_id",
            table,
            "computers",
            ["computer_id"],
            ["id"],
            ondelete="CASCADE"
        )

    op.create_index(
        "ix_monitoring_metrics_computer_time",
        "monitoring_metrics",
        ["computer_id", "created_at"]
    )


def downgrade():
    op.execute("DELETE FROM incidents WHERE computer_id <> 1")
    op.execute("DELETE FROM monitoring_metrics WHERE computer_id <> 1")
    op.drop_index("ix_monitoring_metrics_computer_time", "monitoring_metrics")

    for table in ("monitoring_metrics", "incidents"):
        op.drop_constraint(f"fk_{table}_computer_id", table)
        op.drop_column(table, "computer_id")

    op.drop_table("computers")
