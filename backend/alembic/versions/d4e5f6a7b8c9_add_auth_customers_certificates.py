from alembic import op
import sqlalchemy as sa

revision = "d4e5f6a7b8c9"
down_revision = "c2d3e4f5a6b7"
branch_labels = None
depends_on = None


def _tables():
    bind = op.get_bind()
    insp = sa.inspect(bind)
    return set(insp.get_table_names())


def upgrade():
    existing = _tables()
    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("email", sa.String(200), nullable=False, unique=True, index=True),
            sa.Column("full_name", sa.String(200), nullable=False),
            sa.Column("password_hash", sa.String(255), nullable=False),
            sa.Column("role", sa.Enum("ADMIN", "CUSTOMER", name="user_role"), nullable=False, index=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("company_name", sa.String(200), nullable=True),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
    if "customer_profiles" not in existing:
        op.create_table(
            "customer_profiles",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True, unique=True, index=True),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("company_name", sa.String(200), nullable=True, index=True),
            sa.Column("email", sa.String(200), nullable=False, index=True),
            sa.Column("phone", sa.String(50), nullable=True),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
    cols = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("quotations")}
    if "customer_profile_id" not in cols:
        with op.batch_alter_table("quotations") as batch:
            batch.add_column(sa.Column("customer_profile_id", sa.Integer(), nullable=True))
            batch.create_foreign_key("fk_quotations_customer_profile", "customer_profiles", ["customer_profile_id"], ["id"])
    if "certificates" not in _tables():
        op.create_table(
            "certificates",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("certificate_number", sa.String(50), nullable=False, unique=True, index=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False, unique=True, index=True),
            sa.Column("customer_profile_id", sa.Integer(), sa.ForeignKey("customer_profiles.id"), nullable=True, index=True),
            sa.Column("buyer_name", sa.String(200), nullable=False),
            sa.Column("buyer_company", sa.String(200), nullable=True),
            sa.Column("product_summary", sa.String(500), nullable=False),
            sa.Column("grade_summary", sa.String(200), nullable=False),
            sa.Column("batch_numbers", sa.String(500), nullable=False),
            sa.Column("total_quantity", sa.String(50), nullable=False),
            sa.Column("unit", sa.String(20), nullable=False, server_default="MT"),
            sa.Column("order_number", sa.String(50), nullable=False),
            sa.Column("purchase_date", sa.DateTime(), nullable=False),
            sa.Column("pdf_filename", sa.String(255), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )


def downgrade():
    op.drop_table("certificates")
    with op.batch_alter_table("quotations") as batch:
        batch.drop_column("customer_profile_id")
    op.drop_table("customer_profiles")
    op.drop_table("users")
