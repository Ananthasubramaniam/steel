"""add order item spec snapshot columns

Revision ID: c2d3e4f5a6b7
Revises: b7c1a2d3e4f5
Create Date: 2026-12-15 18:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c2d3e4f5a6b7'
down_revision: Union[str, Sequence[str], None] = 'b7c1a2d3e4f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('order_items') as batch_op:
        batch_op.add_column(sa.Column('category', sa.String(length=100), nullable=True))
        batch_op.add_column(sa.Column('diameter', sa.String(length=50), nullable=True))
        batch_op.add_column(sa.Column('length', sa.String(length=50), nullable=True))
    # Backfill from source product where available.
    conn = op.get_bind()
    conn.execute(sa.text("""
        UPDATE order_items
        SET category = (SELECT p.category FROM products p WHERE p.id = order_items.product_id),
            diameter = (SELECT p.diameter FROM products p WHERE p.id = order_items.product_id),
            length = (SELECT p.length FROM products p WHERE p.id = order_items.product_id)
        WHERE category IS NULL
    """))


def downgrade() -> None:
    with op.batch_alter_table('order_items') as batch_op:
        batch_op.drop_column('length')
        batch_op.drop_column('diameter')
        batch_op.drop_column('category')
