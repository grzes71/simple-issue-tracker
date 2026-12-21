"""Rename default issue types to Polish (Bug -> Błąd, Feature -> Funkcja, Task -> Zadanie)

Revision ID: 0003_polish_issue_type_names
Revises: 0002_add_attachments
Create Date: 2026-12-21 09:05:00.000000

Data-only migration. A type is renamed only if no type with the Polish name
exists yet, so a manually created "Błąd" is never duplicated or overwritten.
Issues keep their type because they reference it by id.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0003_polish_issue_type_names'
down_revision: Union[str, None] = '0002_add_attachments'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RENAMES = [("Bug", "Błąd"), ("Feature", "Funkcja"), ("Task", "Zadanie")]

_RENAME_SQL = sa.text(
    "UPDATE issue_types SET name = :new "
    "WHERE name = :old AND NOT EXISTS (SELECT 1 FROM issue_types t WHERE t.name = :new)"
)


def upgrade() -> None:
    for old, new in RENAMES:
        op.get_bind().execute(_RENAME_SQL, {"old": old, "new": new})


def downgrade() -> None:
    for old, new in RENAMES:
        op.get_bind().execute(_RENAME_SQL, {"old": new, "new": old})
