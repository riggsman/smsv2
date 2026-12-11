"""Tenant subscriptions, plans, reminder logs and additive payment fields

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
Create Date: 2026-11-17
"""

import sqlalchemy as sa

from alembic import op

revision = "e3f4a5b6c7d8"
down_revision = "d2e3f4a5b6c7"
branch_labels = None
depends_on = None

LEGACY_PLAN_CODE = "LEGACY_ACTIVE"


def _inspector():
    return sa.inspect(op.get_bind())


def _add_column(table: str, column: sa.Column) -> None:
    names = {item["name"] for item in _inspector().get_columns(table)}
    if column.name not in names:
        op.add_column(table, column)


def _make_nullable(table: str, column: str) -> None:
    for item in _inspector().get_columns(table):
        if item["name"] == column and not item["nullable"]:
            op.alter_column(table, column, nullable=True)
            return


def _create_index(table: str, name: str, columns: list[str]) -> None:
    existing = {item["name"] for item in _inspector().get_indexes(table)}
    if name not in existing:
        op.create_index(name, table, columns, unique=False)


def _drop_index(table: str, name: str) -> None:
    existing = {item["name"] for item in _inspector().get_indexes(table)}
    if name in existing:
        op.drop_index(name, table_name=table)


def _drop_column(table: str, column: str) -> None:
    names = {item["name"] for item in _inspector().get_columns(table)}
    if column in names:
        op.drop_column(table, column)


def upgrade() -> None:
    tables = set(_inspector().get_table_names())

    if "subscription_plans" not in tables:
        op.create_table(
            "subscription_plans",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(50), nullable=False, unique=True),
            sa.Column("name", sa.String(150), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("price_xaf", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("billing_period", sa.String(20), nullable=False, server_default="MONTHLY"),
            sa.Column("duration_days", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("max_students", sa.Integer(), nullable=True),
            sa.Column("max_users", sa.Integer(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_by", sa.Integer(), nullable=True),
            sa.Column("updated_by", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )

    if "tenant_subscriptions" not in tables:
        op.create_table(
            "tenant_subscriptions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "school_id",
                sa.Integer(),
                sa.ForeignKey("schools.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "plan_id",
                sa.Integer(),
                sa.ForeignKey("subscription_plans.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("status", sa.String(20), nullable=False, server_default="ACTIVE"),
            sa.Column(
                "starts_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_payment_id", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.UniqueConstraint("school_id", name="uq_tenant_subscriptions_school"),
        )

    if "subscription_reminder_logs" not in tables:
        op.create_table(
            "subscription_reminder_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "school_id",
                sa.Integer(),
                sa.ForeignKey("schools.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "subscription_id",
                sa.Integer(),
                sa.ForeignKey("tenant_subscriptions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("lead_days", sa.Integer(), nullable=False),
            sa.Column("channel", sa.String(30), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.UniqueConstraint(
                "subscription_id", "expires_at", "lead_days", "channel",
                name="uq_subscription_reminder_log_dedupe",
            ),
        )

    _create_index(
        "subscription_plans",
        "idx_subscription_plans_active",
        ["is_active", "sort_order"],
    )
    _create_index(
        "tenant_subscriptions",
        "idx_tenant_subscriptions_status",
        ["status"],
    )
    _create_index(
        "tenant_subscriptions",
        "idx_tenant_subscriptions_expires_at",
        ["expires_at"],
    )
    _create_index(
        "subscription_reminder_logs",
        "idx_subscription_reminder_logs_school",
        ["school_id"],
    )

    _add_column(
        "invoices",
        sa.Column(
            "owner_type",
            sa.String(30),
            nullable=False,
            server_default="STUDENT",
        ),
    )
    _add_column("invoices", sa.Column("subscription_id", sa.Integer(), nullable=True))
    _add_column("invoices", sa.Column("plan_id", sa.Integer(), nullable=True))
    _add_column("invoices", sa.Column("period_start", sa.Date(), nullable=True))
    _add_column("invoices", sa.Column("period_end", sa.Date(), nullable=True))
    _make_nullable("invoices", "student_id")

    _add_column("payments", sa.Column("subscription_id", sa.Integer(), nullable=True))
    _add_column("payments", sa.Column("plan_id", sa.Integer(), nullable=True))
    _add_column("payments", sa.Column("provider_reference", sa.String(120), nullable=True))
    _add_column("payments", sa.Column("failure_reason", sa.Text(), nullable=True))
    _make_nullable("payments", "student_id")

    _add_column("receipts", sa.Column("student_id", sa.Integer(), nullable=True))
    _add_column("receipts", sa.Column("amount", sa.Integer(), nullable=True))
    _add_column("receipts", sa.Column("method", sa.String(20), nullable=True))
    _add_column("receipts", sa.Column("status", sa.String(20), nullable=True))
    _add_column("receipts", sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True))

    _create_index("invoices", "idx_invoices_owner_type", ["owner_type"])
    _create_index("invoices", "idx_invoices_subscription", ["subscription_id"])
    _create_index("payments", "idx_payments_subscription", ["subscription_id"])
    _create_index("payments", "idx_payments_provider_reference", ["provider_reference"])

    op.execute(
        sa.text(
            """
            INSERT INTO subscription_plans
                (code, name, description, price_xaf, billing_period, duration_days,
                 is_active, sort_order, created_at, updated_at)
            VALUES
                (:code, 'Legacy Active', 'Grandfathered plan for existing tenants', 0,
                 'ANNUAL', 3650, true, 0, now(), now())
            ON CONFLICT (code) DO NOTHING
            """
        ).bindparams(code=LEGACY_PLAN_CODE)
    )
    op.execute(
        sa.text(
            """
            INSERT INTO tenant_subscriptions
                (school_id, plan_id, status, starts_at, expires_at, created_at, updated_at)
            SELECT schools.id, plans.id, 'ACTIVE', now() - interval '1 day',
                   now() + interval '10 years', now(), now()
            FROM schools
            CROSS JOIN subscription_plans AS plans
            WHERE plans.code = :code
            ON CONFLICT (school_id) DO NOTHING
            """
        ).bindparams(code=LEGACY_PLAN_CODE)
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM tenant_subscriptions "
            "WHERE plan_id IN (SELECT id FROM subscription_plans WHERE code = :code)"
        ).bindparams(code=LEGACY_PLAN_CODE)
    )
    op.execute(
        sa.text("DELETE FROM subscription_plans WHERE code = :code").bindparams(
            code=LEGACY_PLAN_CODE
        )
    )

    _drop_index("payments", "idx_payments_provider_reference")
    _drop_index("payments", "idx_payments_subscription")
    _drop_index("invoices", "idx_invoices_subscription")
    _drop_index("invoices", "idx_invoices_owner_type")

    _drop_column("receipts", "confirmed_at")
    _drop_column("receipts", "status")
    _drop_column("receipts", "method")
    _drop_column("receipts", "amount")
    _drop_column("receipts", "student_id")

    _drop_column("payments", "failure_reason")
    _drop_column("payments", "provider_reference")
    _drop_column("payments", "plan_id")
    _drop_column("payments", "subscription_id")

    _drop_column("invoices", "period_end")
    _drop_column("invoices", "period_start")
    _drop_column("invoices", "plan_id")
    _drop_column("invoices", "subscription_id")
    _drop_column("invoices", "owner_type")

    tables = set(_inspector().get_table_names())
    if "subscription_reminder_logs" in tables:
        _drop_index("subscription_reminder_logs", "idx_subscription_reminder_logs_school")
        op.drop_table("subscription_reminder_logs")
    if "tenant_subscriptions" in tables:
        _drop_index("tenant_subscriptions", "idx_tenant_subscriptions_expires_at")
        _drop_index("tenant_subscriptions", "idx_tenant_subscriptions_status")
        op.drop_table("tenant_subscriptions")
    if "subscription_plans" in tables:
        _drop_index("subscription_plans", "idx_subscription_plans_active")
        op.drop_table("subscription_plans")
