"""add allocation traceability and batch documents

Revision ID: b7c1a2d3e4f5
Revises: 30f1ee35886f
Create Date: 2026-12-15 18:10:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import uuid


# revision identifiers, used by Alembic.
revision: str = 'b7c1a2d3e4f5'
down_revision: Union[str, Sequence[str], None] = '30f1ee35886f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _new_code() -> str:
    return uuid.uuid4().hex[:16].upper()


def upgrade() -> None:
    # --- inventory batch traceability ---
    with op.batch_alter_table('inventory_batches') as batch_op:
        batch_op.add_column(sa.Column('traceability_code', sa.String(length=32), nullable=True))
    # backfill existing rows
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id FROM inventory_batches WHERE traceability_code IS NULL OR traceability_code = ''")).fetchall()
    for (batch_id,) in rows:
        conn.execute(sa.text("UPDATE inventory_batches SET traceability_code = :code WHERE id = :id"), {"code": _new_code(), "id": batch_id})
    with op.batch_alter_table('inventory_batches') as batch_op:
        batch_op.alter_column('traceability_code', existing_type=sa.String(length=32), nullable=False)
        batch_op.create_index('ix_inventory_batches_traceability_code', ['traceability_code'], unique=True)

    # --- batch documents (MTC/certificates) ---
    op.create_table(
        'batch_documents',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('batch_id', sa.Integer(), nullable=False),
        sa.Column('document_type', sa.String(length=50), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('stored_filename', sa.String(length=255), nullable=False),
        sa.Column('content_type', sa.String(length=100), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['batch_id'], ['inventory_batches.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_batch_documents_id'), 'batch_documents', ['id'], unique=False)
    op.create_index(op.f('ix_batch_documents_batch_id'), 'batch_documents', ['batch_id'], unique=False)

    # --- orders: lifecycle timestamps / allow new statuses (stored as string in SQLite) ---
    with op.batch_alter_table('orders') as batch_op:
        batch_op.add_column(sa.Column('updated_at', sa.DateTime(), nullable=True))
    conn = op.get_bind()
    conn.execute(sa.text("UPDATE orders SET updated_at = created_at WHERE updated_at IS NULL"))
    with op.batch_alter_table('orders') as batch_op:
        batch_op.alter_column('updated_at', existing_type=sa.DateTime(), nullable=False)

    # --- order batch allocations (link order items to actual batch reservations) ---
    op.create_table(
        'order_batch_allocations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('order_id', sa.Integer(), nullable=False),
        sa.Column('order_item_id', sa.Integer(), nullable=False),
        sa.Column('batch_id', sa.Integer(), nullable=False),
        sa.Column('quantity', sa.Numeric(precision=14, scale=3), nullable=False),
        sa.Column('status', sa.Enum('RESERVED', 'RELEASED', 'ISSUED', name='allocation_status'), nullable=False),
        sa.Column('reserved_movement_id', sa.Integer(), nullable=True),
        sa.Column('released_movement_id', sa.Integer(), nullable=True),
        sa.Column('issued_movement_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['batch_id'], ['inventory_batches.id']),
        sa.ForeignKeyConstraint(['issued_movement_id'], ['stock_movements.id']),
        sa.ForeignKeyConstraint(['order_id'], ['orders.id']),
        sa.ForeignKeyConstraint(['order_item_id'], ['order_items.id']),
        sa.ForeignKeyConstraint(['released_movement_id'], ['stock_movements.id']),
        sa.ForeignKeyConstraint(['reserved_movement_id'], ['stock_movements.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('order_item_id', 'batch_id', 'status', name='uq_order_batch_alloc_status'),
    )
    op.create_index(op.f('ix_order_batch_allocations_id'), 'order_batch_allocations', ['id'], unique=False)
    op.create_index(op.f('ix_order_batch_allocations_order_id'), 'order_batch_allocations', ['order_id'], unique=False)
    op.create_index(op.f('ix_order_batch_allocations_order_item_id'), 'order_batch_allocations', ['order_item_id'], unique=False)
    op.create_index(op.f('ix_order_batch_allocations_batch_id'), 'order_batch_allocations', ['batch_id'], unique=False)
    op.create_index(op.f('ix_order_batch_allocations_status'), 'order_batch_allocations', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_order_batch_allocations_status'), table_name='order_batch_allocations')
    op.drop_index(op.f('ix_order_batch_allocations_batch_id'), table_name='order_batch_allocations')
    op.drop_index(op.f('ix_order_batch_allocations_order_item_id'), table_name='order_batch_allocations')
    op.drop_index(op.f('ix_order_batch_allocations_order_id'), table_name='order_batch_allocations')
    op.drop_index(op.f('ix_order_batch_allocations_id'), table_name='order_batch_allocations')
    op.drop_table('order_batch_allocations')
    with op.batch_alter_table('orders') as batch_op:
        batch_op.drop_column('updated_at')
    op.drop_index(op.f('ix_batch_documents_batch_id'), table_name='batch_documents')
    op.drop_index(op.f('ix_batch_documents_id'), table_name='batch_documents')
    op.drop_table('batch_documents')
    with op.batch_alter_table('inventory_batches') as batch_op:
        batch_op.drop_index('ix_inventory_batches_traceability_code')
        batch_op.drop_column('traceability_code')
