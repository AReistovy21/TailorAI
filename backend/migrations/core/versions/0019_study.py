"""Study dashboard: areas, calendar events, study sessions.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-09 23:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _uuid_pk() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid(), primary_key=True)


def _user() -> sa.Column[object]:
    return sa.Column(
        "user_id",
        sa.Uuid(),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )


def _file(name: str, ondelete: str, nullable: bool) -> sa.Column[object]:
    return sa.Column(
        name,
        sa.Uuid(),
        sa.ForeignKey("file_entries.id", ondelete=ondelete),
        nullable=nullable,
    )


def _now(name: str) -> sa.Column[object]:
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _stamps() -> list[sa.Column[object]]:
    return [_now("created_at"), _now("updated_at")]


def upgrade() -> None:
    op.create_table(
        "study_areas",
        _uuid_pk(),
        _user(),
        _file("folder_id", "CASCADE", False),
        _file("program_file_id", "SET NULL", True),
        *_stamps(),
    )
    op.create_index(
        "study_areas_user_folder_idx",
        "study_areas",
        ["user_id", "folder_id"],
        unique=True,
    )
    op.create_table(
        "study_events",
        _uuid_pk(),
        _user(),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("time", sa.String(5), nullable=True),
        _file("area_folder_id", "SET NULL", True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("google_event_id", sa.String(200), nullable=True),
        *_stamps(),
    )
    op.create_index("study_events_user_date_idx", "study_events", ["user_id", "date"])
    op.create_table(
        "study_sessions",
        _uuid_pk(),
        _user(),
        _file("area_folder_id", "CASCADE", False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("ref_id", sa.String(100), nullable=True),
        sa.Column("label", sa.String(120), nullable=True),
        _now("started_at"),
    )
    op.create_index(
        "study_sessions_user_started_idx", "study_sessions", ["user_id", "started_at"]
    )


def downgrade() -> None:
    op.drop_table("study_sessions")
    op.drop_table("study_events")
    op.drop_table("study_areas")
