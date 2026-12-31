"""Add container incidents and automatic healing.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

CHECK = "ck_healing_actions_action_type"


def upgrade():
    op.add_column("incidents", sa.Column("target", sa.String(255)))

    op.add_column(
        "healing_actions",
        sa.Column(
            "triggered_by",
            sa.String(20),
            nullable=False,
            server_default="MANUAL"
        )
    )
    op.create_check_constraint(
        "ck_healing_actions_triggered_by",
        "healing_actions",
        "triggered_by IN ('MANUAL', 'AUTOMATIC')"
    )

    op.drop_constraint(CHECK, "healing_actions")
    op.create_check_constraint(
        CHECK,
        "healing_actions",
        "action_type IN ('clear_temp_files', 'restart_monitor', "
        "'restart_service', 'restart_container')"
    )

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(50), primary_key=True),
        sa.Column("value", sa.String(255), nullable=False),
    )


def downgrade():
    op.drop_table("app_settings")
    op.execute(
        "DELETE FROM healing_actions WHERE action_type = 'restart_container'"
    )
    op.drop_constraint(CHECK, "healing_actions")
    op.create_check_constraint(
        CHECK,
        "healing_actions",
        "action_type IN "
        "('clear_temp_files', 'restart_monitor', 'restart_service')"
    )
    op.drop_constraint("ck_healing_actions_triggered_by", "healing_actions")
    op.drop_column("healing_actions", "triggered_by")
    op.drop_column("incidents", "target")
