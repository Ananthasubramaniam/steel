"""Deterministic, idempotent demo-data seed for the TBI Steel prototype.

Creates realistic sample data for the demo workflow:
- admin + customers
- products, warehouses, inventory batches, stock movements
- quotations (requested/quoted/accepted/rejected)
- orders (reserved/dispatched) and a certificate for a dispatched order

Safe by default:
- Dry-run unless --apply is passed.
- Idempotent: re-running does not create duplicates (uses natural keys / seed markers).
- Never deletes or modifies existing business records except adding missing seed records.

Usage (from backend/):
  .\.venv\Scripts\python.exe scripts/seed_demo.py                 # dry-run
  .\.venv\Scripts\python.exe scripts/seed_demo.py --apply         # apply to configured DATABASE_URL
  .\.venv\Scripts\python.exe scripts/seed_demo.py --apply --database-url sqlite:///./steel_demo.db
"""
from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

# Ensure backend/ is importable when run as `python scripts/seed_demo.py`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.db import Base, SessionLocal, _normalize_database_url, _resolve_database_url
from app.core.security import hash_password
from app.models.inventory import BatchStatus, InventoryBatch, MovementType, Product, StockMovement, Warehouse
from app.models.quotation import Order, Quotation, QuotationStatus
from app.models.user import CustomerProfile, User, UserRole
from app.schemas.inventory import InventoryBatchCreate, ProductCreate, StockMovementCreate, WarehouseCreate
from app.schemas.quotation import QuotationCreate, QuotationItemRequest, QuotationQuoteRequest, QuotationItemPrice
from app.services import certificate as certificate_service
from app.services import inventory as inventory_service
from app.services import quotation as quotation_service


SEED_TAG = "[SEED-DEMO]"


def _now() -> datetime:
    return datetime.utcnow()


@dataclass
class SeedStats:
    created: int = 0
    skipped: int = 0

    def add_created(self, label: str) -> None:
        self.created += 1
        print(f"CREATE  {label}")

    def add_skip(self, label: str) -> None:
        self.skipped += 1
        print(f"SKIP    {label} (already exists)")


def ensure_user(db, *, email: str, password: str, full_name: str, role: UserRole, company: str | None = None, phone: str | None = None) -> User:
    email_n = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email_n))
    if not user:
        user = User(
            email=email_n,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
            company_name=company,
            phone=phone,
        )
        db.add(user)
        db.flush()
    if role == UserRole.CUSTOMER:
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
        if not profile:
            db.add(CustomerProfile(
                user_id=user.id,
                name=user.full_name,
                company_name=user.company_name,
                email=user.email,
                phone=user.phone,
                is_active=True,
            ))
            db.flush()
    return user


def ensure_customer_profile(db, user: User) -> CustomerProfile:
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
    if profile:
        return profile
    profile = CustomerProfile(
        user_id=user.id,
        name=user.full_name,
        company_name=user.company_name,
        email=user.email,
        phone=user.phone,
        is_active=True,
    )
    db.add(profile)
    db.flush()
    return profile


def ensure_product(db, stats: SeedStats, payload: ProductCreate) -> Product:
    existing = db.scalar(
        select(Product).where(
            Product.name == payload.name.strip(),
            Product.grade == payload.grade.strip(),
            Product.category == payload.category.strip(),
        )
    )
    if existing:
        stats.add_skip(f"product {existing.name} / {existing.grade}")
        return existing
    product = inventory_service.create_product(db, payload)
    stats.created += 1
    print(f"CREATE  product {product.name} / {product.grade} (id={product.id})")
    return product


def ensure_warehouse(db, stats: SeedStats, payload: WarehouseCreate) -> Warehouse:
    existing = db.scalar(select(Warehouse).where(Warehouse.name == payload.name.strip()))
    if existing:
        stats.add_skip(f"warehouse {existing.name}")
        return existing
    wh = inventory_service.create_warehouse(db, payload)
    stats.created += 1
    print(f"CREATE  warehouse {wh.name} (id={wh.id})")
    return wh


def ensure_batch(db, stats: SeedStats, payload: InventoryBatchCreate) -> InventoryBatch:
    existing = db.scalar(select(InventoryBatch).where(InventoryBatch.batch_number == payload.batch_number.strip()))
    if existing:
        stats.add_skip(f"batch {existing.batch_number}")
        return existing
    batch = inventory_service.create_batch(db, payload)
    stats.created += 1
    print(f"CREATE  batch {batch.batch_number} (id={batch.id}, avail={batch.available_quantity} {batch.unit})")
    return batch


def ensure_movement(db, stats: SeedStats, *, batch: InventoryBatch, movement_type: MovementType, quantity: Decimal, reference: str, notes: str) -> None:
    # Idempotency by (batch_id, movement_type, reference, quantity, notes)
    existing = db.scalar(
        select(StockMovement).where(
            StockMovement.batch_id == batch.id,
            StockMovement.movement_type == movement_type,
            StockMovement.reference == reference,
            StockMovement.quantity == quantity,
            StockMovement.notes == notes,
        )
    )
    if existing:
        stats.add_skip(f"movement {movement_type.value} {quantity} batch={batch.batch_number} ref={reference}")
        return
    inventory_service.record_movement(db, StockMovementCreate(
        batch_id=batch.id,
        movement_type=movement_type,
        quantity=quantity,
        reference=reference,
        notes=notes,
    ))
    stats.created += 1
    print(f"CREATE  movement {movement_type.value} {quantity} batch={batch.batch_number} ref={reference}")


def get_quotation_by_seed_key(db, seed_key: str) -> Quotation | None:
    marker = f"{SEED_TAG} {seed_key}"
    # notes may be exactly the marker or marker + " | <extra>"
    return db.scalar(
        select(Quotation)
        .where((Quotation.notes == marker) | (Quotation.notes.like(marker + " |%")))
        .order_by(Quotation.id.desc())
    )


def ensure_quotation_requested(db, stats: SeedStats, *, seed_key: str, customer: CustomerProfile, items: list[tuple[int, Decimal]], notes_extra: str = "") -> Quotation:
    existing = get_quotation_by_seed_key(db, seed_key)
    if existing:
        stats.add_skip(f"quotation {seed_key} ({existing.quote_number}, {existing.status.value})")
        return existing
    marker = f"{SEED_TAG} {seed_key}"
    notes = marker if not notes_extra else f"{marker} | {notes_extra}"
    q = quotation_service.create_quotation_request(
        db,
        QuotationCreate(
            buyer_name=customer.name,
            buyer_company=customer.company_name,
            buyer_email=customer.email,
            buyer_phone=customer.phone,
            notes=notes,
            items=[QuotationItemRequest(product_id=pid, quantity=qty) for pid, qty in items],
        ),
        customer_profile=customer,
    )
    # Ensure marker is persisted exactly for idempotency (service stores notes as-is).
    stats.created += 1
    print(f"CREATE  quotation {seed_key} ({q.quote_number}, REQUESTED) customer={customer.email}")
    return q


def ensure_quotation_quoted(db, stats: SeedStats, *, seed_key: str, customer: CustomerProfile, items: list[tuple[int, Decimal]], unit_prices: dict[int, Decimal], valid_days: int = 30, admin_notes: str = "Seed demo pricing") -> Quotation:
    q = ensure_quotation_requested(db, stats, seed_key=seed_key, customer=customer, items=items)
    if q.status in (QuotationStatus.QUOTED, QuotationStatus.ACCEPTED, QuotationStatus.REJECTED, QuotationStatus.EXPIRED):
        stats.add_skip(f"quote-pricing {seed_key} ({q.status.value})")
        return quotation_service.get_quotation_or_404(db, q.id)
    # Refresh items
    q = quotation_service.get_quotation_or_404(db, q.id)
    price_items = []
    for item in q.items:
        price = unit_prices.get(item.product_id)
        if price is None:
            # fallback: deterministic default
            price = Decimal("50000.00")
        price_items.append(QuotationItemPrice(item_id=item.id, unit_price=price))
    q = quotation_service.submit_quotation_pricing(db, q.id, QuotationQuoteRequest(
        valid_until=_now() + timedelta(days=valid_days),
        admin_notes=admin_notes,
        items=price_items,
    ))
    stats.created += 1
    print(f"CREATE  quotation-priced {seed_key} ({q.quote_number}, QUOTED)")
    return q


def ensure_quotation_rejected(db, stats: SeedStats, *, seed_key: str, customer: CustomerProfile, items: list[tuple[int, Decimal]], unit_prices: dict[int, Decimal]) -> Quotation:
    q = ensure_quotation_quoted(db, stats, seed_key=seed_key, customer=customer, items=items, unit_prices=unit_prices)
    if q.status == QuotationStatus.REJECTED:
        stats.add_skip(f"quotation-reject {seed_key}")
        return q
    if q.status == QuotationStatus.ACCEPTED:
        stats.add_skip(f"quotation-reject {seed_key} (already accepted)")
        return q
    q = quotation_service.reject_quotation(db, q.id, customer_profile_id=customer.id)
    stats.created += 1
    print(f"CREATE  quotation-rejected {seed_key} ({q.quote_number}, REJECTED)")
    return q


def ensure_quotation_accepted(db, stats: SeedStats, *, seed_key: str, customer: CustomerProfile, items: list[tuple[int, Decimal]], unit_prices: dict[int, Decimal]) -> tuple[Quotation, Order]:
    q = ensure_quotation_quoted(db, stats, seed_key=seed_key, customer=customer, items=items, unit_prices=unit_prices)
    q = quotation_service.get_quotation_or_404(db, q.id)
    if q.status == QuotationStatus.ACCEPTED and q.order is not None:
        order = quotation_service.get_order_by_quotation_id_or_404(db, q.id)
        stats.add_skip(f"quotation-accept {seed_key} ({q.quote_number} -> {order.order_number})")
        return q, order
    q, order = quotation_service.accept_quotation(db, q.id, customer_profile_id=customer.id)
    stats.created += 1
    print(f"CREATE  quotation-accepted {seed_key} ({q.quote_number} -> {order.order_number}, {order.status.value})")
    return q, order


def ensure_order_dispatched(db, stats: SeedStats, order: Order) -> Order:
    order = quotation_service.get_order_or_404(db, order.id)
    if order.status.value == "DISPATCHED":
        stats.add_skip(f"order-dispatch {order.order_number}")
        return order
    order = quotation_service.dispatch_order(db, order.id)
    stats.created += 1
    print(f"CREATE  order-dispatched {order.order_number} (DISPATCHED)")
    return order


def ensure_certificate(db, stats: SeedStats, order: Order) -> None:
    from app.models.certificate import Certificate
    existing = db.scalar(select(Certificate).where(Certificate.order_id == order.id))
    if existing:
        stats.add_skip(f"certificate for order {order.order_number} ({existing.certificate_number})")
        return
    cert = certificate_service.generate_certificate_for_order(db, order.id)
    stats.created += 1
    print(f"CREATE  certificate {cert.certificate_number} for order {order.order_number}")


def _redact_url(url: str) -> str:
    redacted = url
    if "@" in redacted and "://" in redacted:
        prefix, rest = redacted.split("://", 1)
        if "@" in rest:
            _creds, host = rest.rsplit("@", 1)
            redacted = f"{prefix}://***@{host}"
    return redacted


def run_seed(*, apply: bool, database_url_override: str | None = None) -> int:
    from app.core.config import settings
    from app.core import db as dbmod

    effective_url = database_url_override or settings.database_url
    resolved = _resolve_database_url(_normalize_database_url(effective_url))
    mode = "APPLY" if apply else "DRY-RUN"
    print(f"MODE={mode}")
    print(f"DATABASE_URL={_redact_url(resolved)}")
    print(f"SEED_TAG={SEED_TAG}")

    if database_url_override:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        connect_args = {"check_same_thread": False} if resolved.startswith("sqlite") else {}
        engine = create_engine(resolved, connect_args=connect_args)
        dbmod.engine = engine
        dbmod.SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        dbmod.DATABASE_URL = resolved
        globals()["SessionLocal"] = dbmod.SessionLocal
        globals()["engine"] = engine

    if not apply:
        print("Dry-run only. Re-run with --apply to create missing demo records.")
        return 0

    # For Postgres, schema must exist (Alembic-managed). For SQLite, create tables for convenience.
    if resolved.startswith("sqlite"):
        from app.core.db import engine
        Base.metadata.create_all(bind=engine)

    stats = SeedStats()
    db = SessionLocal()
    try:
        # --- Users / customers ---
        existing_admin = db.scalar(select(User).where(User.email == "admin@tbi.com"))
        admin = ensure_user(db, email="admin@tbi.com", password="Admin@123", full_name="TBI Admin", role=UserRole.ADMIN, company="Thirupathy Bright Industries", phone="9876543210")
        db.flush()
        if existing_admin is None:
            stats.add_created("user/admin admin@tbi.com")
        else:
            stats.add_skip("user/admin admin@tbi.com")

        demo_customers = [
            ("buyer@acme.com", "Customer@123", "Acme Buyer", "Acme Constructions", "9000000001"),
            ("purchase@bharatbuild.com", "Customer@123", "Ravi Kumar", "Bharat Buildtech Pvt Ltd", "9000000002"),
            ("orders@shaktiinfra.com", "Customer@123", "Priya Sharma", "Shakti Infra Projects", "9000000003"),
            ("procurement@metroeng.com", "Customer@123", "Arun Menon", "Metro Engineering Works", "9000000004"),
            ("stores@southernsteel.com", "Customer@123", "Lakshmi Narayanan", "Southern Steel Traders", "9000000005"),
        ]
        customer_profiles: list[CustomerProfile] = []
        for email, pwd, name, company, phone in demo_customers:
            before = db.scalar(select(User).where(User.email == email.strip().lower()))
            user = ensure_user(db, email=email, password=pwd, full_name=name, role=UserRole.CUSTOMER, company=company, phone=phone)
            profile = ensure_customer_profile(db, user)
            if before is None:
                stats.add_created(f"user/customer {email}")
            else:
                stats.add_skip(f"user/customer {email}")
            customer_profiles.append(profile)
        db.commit()
        # refresh profiles
        customer_profiles = [db.scalar(select(CustomerProfile).where(CustomerProfile.id == p.id)) for p in customer_profiles]  # type: ignore

        # --- Warehouses ---
        wh1 = ensure_warehouse(db, stats, WarehouseCreate(name="TBI Main Yard", location="Chennai, Tamil Nadu"))
        wh2 = ensure_warehouse(db, stats, WarehouseCreate(name="TBI Dispatch Depot", location="Sriperumbudur, Tamil Nadu"))

        # --- Products (TBI-like) ---
        products_spec = [
            ProductCreate(name="Bright Round Bar", category="Round Bars", grade="EN8D", diameter="25mm", length="6m", unit="MT", description="Cold drawn bright round bar for machining.", shape="Round Bars", finish="Bright (Cold Drawn)", grade_family="Carbon Steel", dimensions="25 mm dia", size_range="16-50 mm", tolerance="h9", min_order_quantity="1 MT", image_key="round-bright"),
            ProductCreate(name="Bright Round Bar", category="Round Bars", grade="EN1A", diameter="20mm", length="6m", unit="MT", description="Free-cutting bright round bar for fast machining.", shape="Round Bars", finish="Bright (Cold Drawn)", grade_family="Free Cutting Steel", dimensions="20 mm dia", size_range="12-40 mm", tolerance="h9", min_order_quantity="1 MT", image_key="round-bright"),
            ProductCreate(name="Bright Square Bar", category="Square Bars", grade="EN8", diameter=None, length="6m", unit="MT", description="Bright square bar for precision components.", shape="Square Bars", finish="Bright (Cold Drawn)", grade_family="Carbon Steel", dimensions="25 x 25 mm", size_range="16-50 mm", tolerance="h11", min_order_quantity="1 MT", image_key="square-bright"),
            ProductCreate(name="Bright Hex Bar", category="Hex Bars", grade="EN1A", diameter=None, length="6m", unit="MT", description="Bright hexagon bar for fasteners and turned parts.", shape="Hex Bars", finish="Bright (Cold Drawn)", grade_family="Free Cutting Steel", dimensions="19 mm A/F", size_range="12-50 mm", tolerance="h11", min_order_quantity="1 MT", image_key="hex-bright"),
            ProductCreate(name="Black Round Bar", category="Round Bars", grade="MS", diameter="32mm", length="6m", unit="MT", description="Hot rolled black round bar for general fabrication.", shape="Round Bars", finish="Black (Hot Rolled)", grade_family="Mild Steel", dimensions="32 mm dia", size_range="20-80 mm", tolerance="mill", min_order_quantity="1 MT", image_key="round-black"),
            ProductCreate(name="Black Flat Bar", category="Flat Bars", grade="IS 2062", diameter=None, length="6m", unit="MT", description="Hot rolled flat bar for structural fabrication.", shape="Flat Bars", finish="Black (Hot Rolled)", grade_family="Mild Steel", dimensions="50 x 10 mm", size_range="25-100 mm width", tolerance="mill", min_order_quantity="1 MT", image_key="flat-black"),
            ProductCreate(name="Bright Flat Bar", category="Flat Bars", grade="EN8", diameter=None, length="6m", unit="MT", description="Bright drawn flat bar for precision engineering.", shape="Flat Bars", finish="Bright (Cold Drawn)", grade_family="Carbon Steel", dimensions="40 x 12 mm", size_range="20-80 mm width", tolerance="h11", min_order_quantity="1 MT", image_key="flat-bright"),
            ProductCreate(name="Black Round Bar", category="Round Bars", grade="EN8", diameter="40mm", length="6m", unit="MT", description="Hot rolled EN8 round for shafts and general engineering.", shape="Round Bars", finish="Black (Hot Rolled)", grade_family="Carbon Steel", dimensions="40 mm dia", size_range="25-100 mm", tolerance="mill", min_order_quantity="1 MT", image_key="round-black"),
        ]
        products: list[Product] = []
        for spec in products_spec:
            products.append(ensure_product(db, stats, spec))

        # map by (name, grade) for convenience
        def P(name: str, grade: str) -> Product:
            for p in products:
                if p.name == name and p.grade == grade:
                    return p
            raise RuntimeError(f"Missing seeded product {name}/{grade}")

        # --- Batches (stock) ---
        batches_spec = [
            ("SEED-BATCH-EN8D-25-01", P("Bright Round Bar", "EN8D"), wh1, Decimal("18.000")),
            ("SEED-BATCH-EN8D-25-02", P("Bright Round Bar", "EN8D"), wh2, Decimal("12.000")),
            ("SEED-BATCH-EN1A-20-01", P("Bright Round Bar", "EN1A"), wh1, Decimal("20.000")),
            ("SEED-BATCH-SQ-EN8-01", P("Bright Square Bar", "EN8"), wh1, Decimal("10.000")),
            ("SEED-BATCH-HEX-EN1A-01", P("Bright Hex Bar", "EN1A"), wh2, Decimal("15.000")),
            ("SEED-BATCH-MS-32-01", P("Black Round Bar", "MS"), wh1, Decimal("30.000")),
            ("SEED-BATCH-FLAT-IS2062-01", P("Black Flat Bar", "IS 2062"), wh2, Decimal("25.000")),
            ("SEED-BATCH-FLAT-EN8-01", P("Bright Flat Bar", "EN8"), wh1, Decimal("8.000")),
            ("SEED-BATCH-EN8-40-01", P("Black Round Bar", "EN8"), wh2, Decimal("16.000")),
        ]
        batches: dict[str, InventoryBatch] = {}
        for batch_no, product, wh, qty in batches_spec:
            batches[batch_no] = ensure_batch(db, stats, InventoryBatchCreate(
                batch_number=batch_no,
                product_id=product.id,
                warehouse_id=wh.id,
                received_quantity=qty,
                unit=product.unit,
                received_at=_now() - timedelta(days=10),
                notes=f"{SEED_TAG} initial receipt",
            ))

        # --- Sample stock movements (in addition to initial receipts) ---
        # Small adjustment in and one issue to show movement history.
        ensure_movement(db, stats, batch=batches["SEED-BATCH-EN1A-20-01"], movement_type=MovementType.ADJUSTMENT_IN, quantity=Decimal("2.000"), reference="SEED-ADJ-001", notes=f"{SEED_TAG} stock recount correction")
        ensure_movement(db, stats, batch=batches["SEED-BATCH-MS-32-01"], movement_type=MovementType.ISSUE, quantity=Decimal("1.500"), reference="SEED-ISSUE-001", notes=f"{SEED_TAG} sample manual issue")
        ensure_movement(db, stats, batch=batches["SEED-BATCH-HEX-EN1A-01"], movement_type=MovementType.ADJUSTMENT_OUT, quantity=Decimal("0.500"), reference="SEED-ADJ-002", notes=f"{SEED_TAG} damaged material adjustment")

        # --- Quotations / Orders / Certificate (demo workflow) ---
        c_acme = next(p for p in customer_profiles if p.email == "buyer@acme.com")
        c_bharat = next(p for p in customer_profiles if p.email == "purchase@bharatbuild.com")
        c_shakti = next(p for p in customer_profiles if p.email == "orders@shaktiinfra.com")
        c_metro = next(p for p in customer_profiles if p.email == "procurement@metroeng.com")
        c_southern = next(p for p in customer_profiles if p.email == "stores@southernsteel.com")

        # Q1: REQUESTED (customer just submitted) - for demo of admin pricing
        ensure_quotation_requested(db, stats, seed_key="RFQ-REQUESTED-1", customer=c_metro, items=[
            (P("Bright Round Bar", "EN8D").id, Decimal("2.000")),
            (P("Bright Square Bar", "EN8").id, Decimal("1.000")),
        ], notes_extra="Urgent machining requirement")

        # Q2: QUOTED (priced, awaiting customer decision)
        ensure_quotation_quoted(db, stats, seed_key="RFQ-QUOTED-1", customer=c_bharat, items=[
            (P("Black Round Bar", "MS").id, Decimal("5.000")),
            (P("Black Flat Bar", "IS 2062").id, Decimal("3.000")),
        ], unit_prices={
            P("Black Round Bar", "MS").id: Decimal("58500.00"),
            P("Black Flat Bar", "IS 2062").id: Decimal("57200.00"),
        }, admin_notes="Valid for 30 days. Includes standard cutting.")

        # Q3: REJECTED (customer rejected after quote)
        ensure_quotation_rejected(db, stats, seed_key="RFQ-REJECTED-1", customer=c_southern, items=[
            (P("Bright Flat Bar", "EN8").id, Decimal("1.500")),
        ], unit_prices={
            P("Bright Flat Bar", "EN8").id: Decimal("72500.00"),
        })

        # Q4: ACCEPTED -> RESERVED order (active order)
        q4, order_reserved = ensure_quotation_accepted(db, stats, seed_key="RFQ-ACCEPTED-RESERVED-1", customer=c_shakti, items=[
            (P("Bright Hex Bar", "EN1A").id, Decimal("2.000")),
            (P("Bright Round Bar", "EN1A").id, Decimal("1.500")),
        ], unit_prices={
            P("Bright Hex Bar", "EN1A").id: Decimal("76000.00"),
            P("Bright Round Bar", "EN1A").id: Decimal("69500.00"),
        })

        # Q5: ACCEPTED -> DISPATCHED order + CERTIFICATE (completed demo case)
        q5, order_dispatched = ensure_quotation_accepted(db, stats, seed_key="RFQ-ACCEPTED-DISPATCHED-1", customer=c_acme, items=[
            (P("Bright Round Bar", "EN8D").id, Decimal("3.000")),
            (P("Black Round Bar", "EN8").id, Decimal("2.000")),
        ], unit_prices={
            P("Bright Round Bar", "EN8D").id: Decimal("68200.00"),
            P("Black Round Bar", "EN8").id: Decimal("61000.00"),
        })
        order_dispatched = ensure_order_dispatched(db, stats, order_dispatched)
        ensure_certificate(db, stats, order_dispatched)

        db.commit()

        # --- Summary ---
        print("")
        print("SEED SUMMARY")
        print(f"  created={stats.created} skipped={stats.skipped}")
        # quick counts
        print(f"  users={db.scalar(select(func_count(User)))}")
        print(f"  customers={db.scalar(select(func_count(CustomerProfile)))}")
        print(f"  products={db.scalar(select(func_count(Product)))}")
        print(f"  warehouses={db.scalar(select(func_count(Warehouse)))}")
        print(f"  batches={db.scalar(select(func_count(InventoryBatch)))}")
        print(f"  movements={db.scalar(select(func_count(StockMovement)))}")
        print(f"  quotations={db.scalar(select(func_count(Quotation)))}")
        print(f"  orders={db.scalar(select(func_count(Order)))}")
        from app.models.certificate import Certificate
        print(f"  certificates={db.scalar(select(func_count(Certificate)))}")
        print("")
        print("DEMO LOGINS")
        print("  admin:    admin@tbi.com / Admin@123")
        print("  customer: buyer@acme.com / Customer@123")
        print("  customer: purchase@bharatbuild.com / Customer@123")
        print("  customer: orders@shaktiinfra.com / Customer@123")
        print("  customer: procurement@metroeng.com / Customer@123")
        print("  customer: stores@southernsteel.com / Customer@123")
        return 0
    finally:
        db.close()


def func_count(model):
    from sqlalchemy import func
    return func.count(model.id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed deterministic demo data (idempotent). Dry-run by default.")
    parser.add_argument("--apply", action="store_true", help="Actually write seed data to the configured database")
    parser.add_argument("--database-url", default=None, help="Override DATABASE_URL for this run (recommended for fresh test DB)")
    args = parser.parse_args()

    raise SystemExit(run_seed(apply=bool(args.apply), database_url_override=args.database_url))


if __name__ == "__main__":
    main()





