"""Add TBI product specification fields and certificate detail snapshots.

Purely additive: existing products, batches, quotations, orders and certificates
are left untouched. Nullable columns let legacy records remain valid.
"""

from alembic import op
import sqlalchemy as sa

revision = "f1a2b3c4d5e6"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None

PRODUCT_COLUMNS = [
    ("shape", sa.String(80)),
    ("finish", sa.String(80)),
    ("grade_family", sa.String(100)),
    ("dimensions", sa.String(120)),
    ("size_range", sa.String(160)),
    ("tolerance", sa.String(160)),
    ("processing", sa.String(240)),
    ("min_order_quantity", sa.String(120)),
    ("image_key", sa.String(80)),
]

SNAPSHOT_COLUMNS = [
    ("shape", sa.String(80)),
    ("finish", sa.String(80)),
    ("dimensions", sa.String(120)),
]

CERTIFICATE_COLUMNS = [
    ("shape_summary", sa.String(200)),
    ("finish_summary", sa.String(200)),
    ("dimensions_summary", sa.String(300)),
]


def _add_columns(table: str, columns: list[tuple[str, sa.types.TypeEngine]]) -> None:
    existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}
    to_add = [(name, typ) for name, typ in columns if name not in existing]
    if not to_add:
        return
    with op.batch_alter_table(table) as batch:
        for name, typ in to_add:
            batch.add_column(sa.Column(name, typ, nullable=True))


def upgrade():
    _add_columns("products", PRODUCT_COLUMNS)
    _add_columns("quotation_items", SNAPSHOT_COLUMNS)
    _add_columns("order_items", SNAPSHOT_COLUMNS)
    _add_columns("certificates", CERTIFICATE_COLUMNS)


def downgrade():
    # Downgrade is intentionally conservative: no business data is ever removed.
    pass
