from datetime import datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import BatchDocument, BatchStatus, InventoryBatch, MovementType, Product, StockMovement, Warehouse
from app.schemas.inventory import (
    InventoryBatchCreate,
    ProductCreate,
    ProductUpdate,
    StockMovementCreate,
    WarehouseCreate,
)


def _qty(value: Decimal | float | int) -> Decimal:
    """Normalize quantities to Decimal with 3dp precision."""
    return Decimal(str(value)).quantize(Decimal("0.001"))


def _ensure_positive(quantity: Decimal, field: str = "quantity") -> Decimal:
    q = _qty(quantity)
    if q <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{field} must be greater than zero.",
        )
    return q


# ---------- Products ----------

def list_products(db: Session) -> list[Product]:
    products = list(db.scalars(select(Product).order_by(Product.name.asc(), Product.id.asc())).all())
    if not products:
        return products
    rows = db.execute(
        select(InventoryBatch.product_id, func.coalesce(func.sum(InventoryBatch.available_quantity), 0))
        .where(InventoryBatch.status == BatchStatus.OPEN)
        .group_by(InventoryBatch.product_id)
    ).all()
    avail = {pid: _qty(total) for pid, total in rows}
    for p in products:
        # Attach computed availability for the read schema (not persisted on Product).
        setattr(p, "available_quantity", avail.get(p.id, Decimal("0.000")))
    return products


def create_product(db: Session, payload: ProductCreate) -> Product:
    existing = db.scalar(
        select(Product).where(
            Product.name == payload.name.strip(),
            Product.grade == payload.grade.strip(),
            Product.category == payload.category.strip(),
        )
    )
    # Allow same name across different grades/categories; only block exact duplicates.
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with the same name, category, and grade already exists.",
        )

    product = Product(
        name=payload.name.strip(),
        category=payload.category.strip(),
        grade=payload.grade.strip(),
        diameter=payload.diameter.strip() if payload.diameter else None,
        length=payload.length.strip() if payload.length else None,
        unit=payload.unit.strip(),
        description=payload.description.strip() if payload.description else None,
        shape=payload.shape.strip() if payload.shape else None,
        finish=payload.finish.strip() if payload.finish else None,
        grade_family=payload.grade_family.strip() if payload.grade_family else None,
        dimensions=payload.dimensions.strip() if payload.dimensions else None,
        size_range=payload.size_range.strip() if payload.size_range else None,
        tolerance=payload.tolerance.strip() if payload.tolerance else None,
        processing=payload.processing.strip() if payload.processing else None,
        min_order_quantity=payload.min_order_quantity.strip() if payload.min_order_quantity else None,
        image_key=payload.image_key.strip() if payload.image_key else None,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


def update_product(db: Session, product_id: int, payload: ProductUpdate) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    changes = payload.model_dump(exclude_unset=True)
    required = {"name", "category", "grade", "unit"}
    for field in required.intersection(changes):
        value = changes[field]
        if value is None or not value.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be empty.",
            )
        changes[field] = value.strip()

    identity = {
        "name": changes.get("name", product.name),
        "category": changes.get("category", product.category),
        "grade": changes.get("grade", product.grade),
    }
    duplicate = db.scalar(
        select(Product).where(
            Product.id != product_id,
            Product.name == identity["name"],
            Product.category == identity["category"],
            Product.grade == identity["grade"],
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with the same name, category, and grade already exists.",
        )

    for field, value in changes.items():
        if isinstance(value, str):
            value = value.strip() or None
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


# ---------- Warehouses ----------

def list_warehouses(db: Session) -> list[Warehouse]:
    return list(db.scalars(select(Warehouse).order_by(Warehouse.name.asc())).all())


def create_warehouse(db: Session, payload: WarehouseCreate) -> Warehouse:
    existing = db.scalar(select(Warehouse).where(Warehouse.name == payload.name.strip()))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A warehouse with this name already exists.",
        )

    warehouse = Warehouse(name=payload.name.strip(), location=payload.location.strip())
    db.add(warehouse)
    db.commit()
    db.refresh(warehouse)
    return warehouse


# ---------- Batches ----------

def list_batches(
    db: Session,
    *,
    product_id: int | None = None,
    warehouse_id: int | None = None,
    status_filter: BatchStatus | None = None,
) -> list[InventoryBatch]:
    stmt = (
        select(InventoryBatch)
        .options(joinedload(InventoryBatch.product), joinedload(InventoryBatch.warehouse))
        .order_by(InventoryBatch.received_at.desc(), InventoryBatch.id.desc())
    )
    if product_id is not None:
        stmt = stmt.where(InventoryBatch.product_id == product_id)
    if warehouse_id is not None:
        stmt = stmt.where(InventoryBatch.warehouse_id == warehouse_id)
    if status_filter is not None:
        stmt = stmt.where(InventoryBatch.status == status_filter)
    return list(db.scalars(stmt).unique().all())


def get_batch_or_404(db: Session, batch_id: int) -> InventoryBatch:
    batch = db.scalar(
        select(InventoryBatch)
        .options(
            joinedload(InventoryBatch.product),
            joinedload(InventoryBatch.warehouse),
            joinedload(InventoryBatch.documents),
        )
        .where(InventoryBatch.id == batch_id)
    )
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory batch not found.")
    return batch


def create_batch(db: Session, payload: InventoryBatchCreate) -> InventoryBatch:
    received_qty = _ensure_positive(payload.received_quantity, "received_quantity")

    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    warehouse = db.get(Warehouse, payload.warehouse_id)
    if not warehouse:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Warehouse not found.")

    existing = db.scalar(
        select(InventoryBatch).where(InventoryBatch.batch_number == payload.batch_number.strip())
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Batch number already exists. Batch numbers must be unique.",
        )

    batch = InventoryBatch(
        batch_number=payload.batch_number.strip(),
        product_id=product.id,
        warehouse_id=warehouse.id,
        received_quantity=received_qty,
        available_quantity=received_qty,  # server-controlled; never client-set directly
        reserved_quantity=_qty(0),
        unit=payload.unit.strip() or product.unit,
        received_at=payload.received_at or datetime.utcnow(),
        status=BatchStatus.OPEN,
    )
    db.add(batch)
    db.flush()  # get batch.id for movement FK

    # Record the initial receipt as a stock movement for auditability.
    db.add(
        StockMovement(
            batch_id=batch.id,
            movement_type=MovementType.RECEIPT,
            quantity=received_qty,
            reference=batch.batch_number,
            notes=payload.notes.strip() if payload.notes else "Initial batch receipt",
        )
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Handles race condition on unique batch_number.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Batch number already exists. Batch numbers must be unique.",
        )

    return get_batch_or_404(db, batch.id)


# ---------- Stock movements ----------

def list_movements(db: Session, *, batch_id: int | None = None) -> list[StockMovement]:
    stmt = (
        select(StockMovement)
        .options(joinedload(StockMovement.batch))
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
    )
    if batch_id is not None:
        stmt = stmt.where(StockMovement.batch_id == batch_id)
    movements = list(db.scalars(stmt).unique().all())
    # populate batch_number for the read schema
    for m in movements:
        m.batch_number = m.batch.batch_number if m.batch else None  # type: ignore[attr-defined]
    return movements


def _apply_movement(batch: InventoryBatch, movement_type: MovementType, quantity: Decimal) -> None:
    """
    Apply a stock movement to batch balances.
    Balances are server-controlled; this is the only place they change.
    Raises 409 on invalid transitions / negative inventory.
    """
    available = _qty(batch.available_quantity)
    reserved = _qty(batch.reserved_quantity)
    received = _qty(batch.received_quantity)
    qty = _qty(quantity)

    if batch.status == BatchStatus.CLOSED and movement_type not in (
        MovementType.ADJUSTMENT_IN,
        MovementType.RECEIPT,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot record movements for a closed batch.",
        )

    if movement_type == MovementType.RECEIPT:
        available += qty
        received += qty
    elif movement_type == MovementType.ISSUE:
        if qty > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient available quantity. Available: {available}, requested: {qty}.",
            )
        available -= qty
    elif movement_type == MovementType.RESERVE:
        if qty > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient available quantity to reserve. Available: {available}, requested: {qty}.",
            )
        available -= qty
        reserved += qty
    elif movement_type == MovementType.RELEASE:
        if qty > reserved:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient reserved quantity to release. Reserved: {reserved}, requested: {qty}.",
            )
        reserved -= qty
        available += qty
    elif movement_type == MovementType.DISPATCH:
        # Convert reserved stock into issued/dispatched stock. Does not touch available.
        if qty > reserved:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient reserved quantity to dispatch. Reserved: {reserved}, requested: {qty}.",
            )
        reserved -= qty
    elif movement_type == MovementType.ADJUSTMENT_IN:
        available += qty
        received += qty
    elif movement_type == MovementType.ADJUSTMENT_OUT:
        if qty > available:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient available quantity for adjustment. Available: {available}, requested: {qty}.",
            )
        available -= qty
        received -= qty
        if received < 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Adjustment would make received quantity negative.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported movement type: {movement_type}.",
        )

    # Final invariant checks (defensive).
    if available < 0 or reserved < 0 or received < 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Operation would result in negative inventory.",
        )

    batch.available_quantity = available
    batch.reserved_quantity = reserved
    batch.received_quantity = received
    # Auto-close when fully depleted; reopen if stock comes back in.
    if available == 0 and reserved == 0:
        batch.status = BatchStatus.CLOSED
    else:
        batch.status = BatchStatus.OPEN


def _record_movement_no_commit(
    db: Session,
    *,
    batch: InventoryBatch,
    movement_type: MovementType,
    quantity: Decimal,
    reference: str | None = None,
    notes: str | None = None,
) -> StockMovement:
    """Apply a movement to a loaded batch and stage the movement row. Caller owns transaction."""
    qty = _ensure_positive(quantity, "quantity")
    _apply_movement(batch, movement_type, qty)
    movement = StockMovement(
        batch_id=batch.id,
        movement_type=movement_type,
        quantity=qty,
        reference=reference.strip() if reference else None,
        notes=notes.strip() if notes else None,
    )
    db.add(movement)
    db.flush()  # assigns movement.id for allocation linkage
    movement.batch_number = batch.batch_number  # type: ignore[attr-defined]
    return movement


def record_movement(db: Session, payload: StockMovementCreate) -> StockMovement:
    """
    Record a stock movement and update the batch balances atomically.
    Uses a DB transaction; balances are computed server-side only.
    """
    batch = db.get(InventoryBatch, payload.batch_id)
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory batch not found.")

    movement = _record_movement_no_commit(
        db,
        batch=batch,
        movement_type=payload.movement_type,
        quantity=payload.quantity,
        reference=payload.reference,
        notes=payload.notes,
    )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not record stock movement due to a data conflict.",
        )

    db.refresh(movement)
    movement.batch_number = batch.batch_number  # type: ignore[attr-defined]
    return movement

