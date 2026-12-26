"""add missing postgres enum values for order and movement status

Revision ID: a1b2c3d4e5f6
Revises: f1a2b3c4d5e6
Create Date: 2026-03-11 15:10:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ORDER_STATUS_VALUES = ["RESERVED", "DISPATCHED", "CANCELLED"]
MOVEMENT_TYPE_VALUES = ["DISPATCH"]


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _add_enum_values(enum_name: str, values: list[str]) -> None:
    if not _is_postgres():
        # SQLite stores enums as strings; no enum type to alter.
        return
    # ADD VALUE IF NOT EXISTS cannot run inside a transaction on some Postgres
    # setups; use autocommit block. Values are only added, never removed.
    with op.get_context().autocommit_block():
        for value in values:
            op.execute(sa.text(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS '{value}'"))


def upgrade() -> None:
    _add_enum_values("order_status", ORDER_STATUS_VALUES)
    _add_enum_values("movement_type", MOVEMENT_TYPE_VALUES)


def downgrade() -> None:
    # Postgres enum values cannot be removed safely without recreating the type.
    # Downgrade is intentionally conservative (no data/type destruction).
    pass