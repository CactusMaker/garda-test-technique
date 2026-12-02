"""Create scheduling tables

Revision ID: fa3d217ec59d
Revises:
Create Date: 2026-12-02 08:59:35.663122

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "fa3d217ec59d"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "agents",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
    )
    op.create_table(
        "qualifications",
        sa.Column("code", sa.Text(), primary_key=True),
    )
    op.create_table(
        "shifts",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("site", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("headcount", sa.Integer(), nullable=False),
        sa.CheckConstraint("ends_at > starts_at", name="ck_shifts_valid_window"),
        sa.CheckConstraint("headcount > 0", name="ck_shifts_positive_headcount"),
    )
    op.create_table(
        "agent_qualifications",
        sa.Column("agent_id", sa.Text(), sa.ForeignKey("agents.id"), primary_key=True),
        sa.Column(
            "qualification_code",
            sa.Text(),
            sa.ForeignKey("qualifications.code"),
            primary_key=True,
        ),
        sa.Column("expires_on", sa.Date(), nullable=False),
    )
    op.create_index(
        "ix_agent_qualifications_qualification_code",
        "agent_qualifications",
        ["qualification_code"],
    )
    op.create_table(
        "shift_required_qualifications",
        sa.Column("shift_id", sa.Text(), sa.ForeignKey("shifts.id"), primary_key=True),
        sa.Column(
            "qualification_code",
            sa.Text(),
            sa.ForeignKey("qualifications.code"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_shift_required_qualifications_qualification_code",
        "shift_required_qualifications",
        ["qualification_code"],
    )
    op.create_table(
        "assignments",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("shift_id", sa.Text(), sa.ForeignKey("shifts.id"), nullable=False),
        sa.Column("agent_id", sa.Text(), sa.ForeignKey("agents.id"), nullable=False),
        sa.UniqueConstraint("shift_id", "agent_id", name="uq_assignments_shift_agent"),
    )
    op.create_index("ix_assignments_agent_id", "assignments", ["agent_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_assignments_agent_id", table_name="assignments")
    op.drop_table("assignments")
    op.drop_index(
        "ix_shift_required_qualifications_qualification_code",
        table_name="shift_required_qualifications",
    )
    op.drop_table("shift_required_qualifications")
    op.drop_index(
        "ix_agent_qualifications_qualification_code",
        table_name="agent_qualifications",
    )
    op.drop_table("agent_qualifications")
    op.drop_table("shifts")
    op.drop_table("qualifications")
    op.drop_table("agents")
