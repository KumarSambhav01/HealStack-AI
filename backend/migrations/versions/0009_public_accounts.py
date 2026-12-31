"""Add public accounts and the backends they have checked.

Revision ID: 0009
Revises: 0008
"""
from alembic import op
import sqlalchemy as sa


revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def _time(name, **options):
    return sa.Column(name, sa.DateTime(timezone=True), **options)


def _now(name):
    return _time(name, nullable=False, server_default=sa.func.now())


def upgrade():
    # Email addresses are used as user names.
    op.alter_column("users", "username", type_=sa.String(254))

    # Everyone who already has an account owns this installation.
    op.add_column("users", sa.Column(
        "is_admin", sa.Boolean(), nullable=False, server_default=sa.true()
    ))
    op.alter_column("users", "is_admin", server_default=sa.false())
    op.add_column("users", sa.Column(
        "is_blocked", sa.Boolean(), nullable=False, server_default=sa.false()
    ))
    op.add_column("users", sa.Column(
        "email_alerts", sa.Boolean(), nullable=False, server_default=sa.true()
    ))
    op.add_column("users", sa.Column("telegram_chat_id", sa.String(32)))
    op.add_column("users", sa.Column("telegram_code_hash", sa.String(64)))
    op.add_column("users", _time("telegram_code_expires_at"))

    op.create_table(
        "email_tokens",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("password_hash", sa.String(255)),
        _now("created_at"),
        _time("expires_at", nullable=False),
        sa.CheckConstraint(
            "purpose IN ('SIGN_UP', 'RESET')", name="ck_email_tokens_purpose"
        ),
    )
    op.create_index("ix_email_tokens_email", "email_tokens", ["email"])

    op.create_table(
        "endpoints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False
        ),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("is_paused", sa.Boolean(), nullable=False),
        sa.Column("state", sa.String(10), nullable=False),
        sa.Column("failures", sa.Integer(), nullable=False),
        _now("next_check_at"),
        _now("created_at"),
        sa.CheckConstraint(
            "state IN ('WAITING', 'UP', 'DOWN')", name="ck_endpoints_state"
        ),
    )
    op.create_index("ix_endpoints_user_id", "endpoints", ["user_id"])
    op.create_index("ix_endpoints_next_check_at", "endpoints", ["next_check_at"])

    op.create_table(
        "endpoint_checks",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "endpoint_id",
            sa.Integer(),
            sa.ForeignKey("endpoints.id", ondelete="CASCADE"),
            nullable=False
        ),
        _now("checked_at"),
        sa.Column("problem", sa.String(20)),
        sa.Column("status_code", sa.Integer()),
        sa.Column("response_ms", sa.Integer()),
    )
    op.create_index(
        "ix_endpoint_checks_endpoint_time",
        "endpoint_checks",
        ["endpoint_id", "checked_at"]
    )

    op.create_table(
        "outages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "endpoint_id",
            sa.Integer(),
            sa.ForeignKey("endpoints.id", ondelete="CASCADE"),
            nullable=False
        ),
        _time("started_at", nullable=False),
        _time("ended_at"),
        sa.Column("problem", sa.String(20), nullable=False),
        sa.Column("status_code", sa.Integer()),
        sa.Column("evidence", sa.Text()),
    )
    op.create_index(
        "ix_outages_endpoint_time", "outages", ["endpoint_id", "started_at"]
    )
    op.create_index(
        "uq_outages_one_open",
        "outages",
        ["endpoint_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL")
    )

    # An alert now belongs to an incident of this installation, or to an
    # outage of someone's backend.
    op.alter_column("alerts", "incident_id", nullable=True)
    op.add_column("alerts", sa.Column(
        "outage_id",
        sa.Integer(),
        sa.ForeignKey(
            "outages.id", ondelete="CASCADE", name="fk_alerts_outage_id"
        )
    ))
    op.add_column("alerts", sa.Column("recipient", sa.String(254)))
    op.create_check_constraint(
        "ck_alerts_subject",
        "alerts",
        "(incident_id IS NULL) <> (outage_id IS NULL)"
    )


def downgrade():
    op.execute("DELETE FROM alerts WHERE incident_id IS NULL")
    op.drop_constraint("ck_alerts_subject", "alerts")
    op.drop_column("alerts", "recipient")
    op.drop_column("alerts", "outage_id")
    op.alter_column("alerts", "incident_id", nullable=False)
    op.drop_table("outages")
    op.drop_table("endpoint_checks")
    op.drop_table("endpoints")
    op.drop_table("email_tokens")
    # Without roles everyone would be an owner, so only owners stay.
    op.execute("DELETE FROM users WHERE NOT is_admin")
    for name in (
        "telegram_code_expires_at", "telegram_code_hash", "telegram_chat_id",
        "email_alerts", "is_blocked", "is_admin"
    ):
        op.drop_column("users", name)
    op.alter_column("users", "username", type_=sa.String(50))
