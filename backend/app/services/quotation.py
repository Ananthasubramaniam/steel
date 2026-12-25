from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import BatchStatus, InventoryBatch, MovementType, Product
from app.models.quotation import (
    AllocationStatus,
    Order,
    OrderBatchAllocation,
    OrderItem,
    OrderStatus,
    Quotation,
    QuotationItem,
    QuotationStatus,
)
from app.schemas.quotation import QuotationCreate, QuotationQuoteRequest
from app.services.inventory import _record_movement_no_commit


def _money(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _qty(value: Decimal | float | int) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.001"))


def _utcnow() -> datetime:
    # Store as naive UTC for SQLite consistency; accept aware inputs by converting.
    return datetime.utcnow()


def _as_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _next_quote_number(db: Session) -> str:
    year = _utcnow().year
    count = db.scalar(select(func.count()).select_from(Quotation)) or 0
    # count+1 is fine; unique constraint protects against races.
    return f"Q-{year}-{count + 1:04d}"


def _next_order_number(db: Session) -> str:
    year = _utcnow().year
    count = db.scalar(select(func.count()).select_from(Order)) or 0
    return f"SO-{year}-{count + 1:04d}"


def _maybe_expire(quotation: Quotation) -> bool:
    """Mark QUOTED quotations as EXPIRED when past validity. Caller must commit."""
    if (
        quotation.status == QuotationStatus.QUOTED
        and quotation.valid_until is not None
        and quotation.valid_until < _utcnow()
    ):
        quotation.status = QuotationStatus.EXPIRED
        quotation.updated_at = _utcnow()
        return True
    return False


def list_quotations(db: Session, *, status_filter: QuotationStatus | None = None, customer_profile_id: int | None = None) -> list[Quotation]:
    stmt = (
        select(Quotation)
        .options(joinedload(Quotation.items), joinedload(Quotation.order).joinedload(Order.items))
        .order_by(Quotation.created_at.desc(), Quotation.id.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(Quotation.status == status_filter)
    if customer_profile_id is not None:
        stmt = stmt.where(Quotation.customer_profile_id == customer_profile_id)
    quotations = list(db.scalars(stmt).unique().all())

    # Lazily mark expired quotations so status stays accurate.
    changed = False
    for q in quotations:
        if status_filter in (None, QuotationStatus.EXPIRED, QuotationStatus.QUOTED):
            if _maybe_expire(q):
                changed = True
    if changed:
        db.commit()
        for q in quotations:
            db.refresh(q)
    return quotations


def get_quotation_or_404(db: Session, quotation_id: int) -> Quotation:
    quotation = db.scalar(
        select(Quotation)
        .options(joinedload(Quotation.items), joinedload(Quotation.order).joinedload(Order.items))
        .where(Quotation.id == quotation_id)
    )
    if not quotation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    if _maybe_expire(quotation):
        db.commit()
        db.refresh(quotation)
    return quotation


def create_quotation_request(db: Session, payload: QuotationCreate, *, customer_profile=None) -> Quotation:
    if not payload.items:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="At least one item is required.")

    # Validate products exist and quantities are positive; snapshot specs.
    product_ids = [item.product_id for item in payload.items]
    products = list(db.scalars(select(Product).where(Product.id.in_(product_ids))).all())
    products_by_id = {p.id: p for p in products}

    missing = [pid for pid in product_ids if pid not in products_by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product(s) not found: {', '.join(map(str, sorted(set(missing))))}.",
        )

    # Aggregate requested quantities per product (also catches duplicate lines) and validate against available inventory.
    requested_by_product: dict[int, Decimal] = {}
    for item in payload.items:
        qty = _qty(item.quantity)
        if qty <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Requested quantity must be greater than zero.",
            )
        requested_by_product[item.product_id] = requested_by_product.get(item.product_id, Decimal("0.000")) + qty

    shortages: list[str] = []
    for product_id, required in requested_by_product.items():
        available = _available_stock_for_product(db, product_id)
        if required > available:
            p = products_by_id[product_id]
            shortages.append(f"{p.name} ({p.grade}): requested {required} {p.unit}, available {available} {p.unit}")
    if shortages:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Requested quantity exceeds available inventory. " + "; ".join(shortages),
        )

    buyer_name = payload.buyer_name.strip()
    buyer_company = payload.buyer_company.strip() if payload.buyer_company else None
    buyer_email = payload.buyer_email.strip().lower()
    buyer_phone = payload.buyer_phone.strip() if payload.buyer_phone else None
    customer_profile_id = None
    if customer_profile is not None:
        customer_profile_id = customer_profile.id
        # Trust profile identity for customer-submitted RFQs.
        buyer_name = customer_profile.name or buyer_name
        buyer_company = customer_profile.company_name or buyer_company
        buyer_email = customer_profile.email or buyer_email
        buyer_phone = customer_profile.phone or buyer_phone

    quote = Quotation(
        quote_number=_next_quote_number(db),
        customer_profile_id=customer_profile_id,
        buyer_name=buyer_name,
        buyer_company=buyer_company,
        buyer_email=buyer_email,
        buyer_phone=buyer_phone,
        status=QuotationStatus.REQUESTED,
        currency="INR",
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(quote)
    db.flush()

    for item in payload.items:
        qty = _qty(item.quantity)
        product = products_by_id[item.product_id]
        db.add(
            QuotationItem(
                quotation_id=quote.id,
                product_id=product.id,
                product_name=product.name,
                category=product.category,
                grade=product.grade,
                diameter=product.diameter,
                length=product.length,
                shape=product.shape,
                finish=product.finish,
                dimensions=product.dimensions,
                unit=product.unit,
                requested_quantity=qty,
            )
        )

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create quotation due to a conflict. Please retry.",
        )
    return get_quotation_or_404(db, quote.id)


def submit_quotation_pricing(db: Session, quotation_id: int, payload: QuotationQuoteRequest) -> Quotation:
    quotation = db.scalar(
        select(Quotation).options(joinedload(Quotation.items)).where(Quotation.id == quotation_id)
    )
    if not quotation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")

    _maybe_expire(quotation)
    if quotation.status != QuotationStatus.REQUESTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only REQUESTED quotations can be priced. Current status: {quotation.status.value}.",
        )

    valid_until = _as_naive_utc(payload.valid_until)
    if valid_until <= _utcnow():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="valid_until must be in the future.",
        )

    items_by_id = {item.id: item for item in quotation.items}
    payload_item_ids = [p.item_id for p in payload.items]
    if len(set(payload_item_ids)) != len(payload_item_ids):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Duplicate item IDs in pricing payload.")
    if set(payload_item_ids) != set(items_by_id.keys()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Pricing must be provided for every quotation item.",
        )

    subtotal = Decimal("0.00")
    for price in payload.items:
        item = items_by_id.get(price.item_id)
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Quotation item {price.item_id} not found.")
        unit_price = _money(price.unit_price)
        if unit_price < 0:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unit price cannot be negative.")
        line_total = _money(Decimal(str(item.requested_quantity)) * unit_price)
        item.unit_price = unit_price
        item.line_total = line_total
        subtotal += line_total

    quotation.subtotal_amount = _money(subtotal)
    quotation.valid_until = valid_until
    quotation.admin_notes = payload.admin_notes.strip() if payload.admin_notes else None
    quotation.status = QuotationStatus.QUOTED
    quotation.quoted_at = _utcnow()
    quotation.updated_at = _utcnow()

    db.commit()
    return get_quotation_or_404(db, quotation.id)


def reject_quotation(db: Session, quotation_id: int, *, customer_profile_id: int | None = None) -> Quotation:
    quotation = db.scalar(
        select(Quotation).options(joinedload(Quotation.items)).where(Quotation.id == quotation_id)
    )
    if not quotation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    if customer_profile_id is not None and quotation.customer_profile_id != customer_profile_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    _maybe_expire(quotation)
    if quotation.status not in (QuotationStatus.REQUESTED, QuotationStatus.QUOTED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only REQUESTED or QUOTED quotations can be rejected. Current status: {quotation.status.value}.",
        )

    quotation.status = QuotationStatus.REJECTED
    quotation.decided_at = _utcnow()
    quotation.updated_at = _utcnow()
    db.commit()
    return get_quotation_or_404(db, quotation.id)


def _available_stock_for_product(db: Session, product_id: int) -> Decimal:
    total = db.scalar(
        select(func.coalesce(func.sum(InventoryBatch.available_quantity), 0)).where(
            InventoryBatch.product_id == product_id,
            InventoryBatch.status == BatchStatus.OPEN,
        )
    )
    return _qty(total or 0)


def _reserve_stock_for_order_item(
    db: Session,
    *,
    order: Order,
    order_item: OrderItem,
) -> list[OrderBatchAllocation]:
    """
    Allocate requested quantity from actual OPEN inventory batches (FIFO by received_at).
    Creates RESERVE stock movements (recorded history) and OrderBatchAllocation rows.
    Caller owns transaction. Rows are locked to prevent double-reservation races.
    """
    remaining = _qty(order_item.quantity)
    allocations: list[OrderBatchAllocation] = []

    batches = list(
        db.scalars(
            select(InventoryBatch)
            .where(
                InventoryBatch.product_id == order_item.product_id,
                InventoryBatch.status == BatchStatus.OPEN,
                InventoryBatch.available_quantity > 0,
            )
            .order_by(InventoryBatch.received_at.asc(), InventoryBatch.id.asc())
            .with_for_update()
        ).all()
    )

    for batch in batches:
        if remaining <= 0:
            break
        available = _qty(batch.available_quantity)
        if available <= 0:
            continue
        take = remaining if remaining <= available else available
        movement = _record_movement_no_commit(
            db,
            batch=batch,
            movement_type=MovementType.RESERVE,
            quantity=take,
            reference=order.order_number,
            notes=f"Reserved for order {order.order_number} item {order_item.id} ({order_item.product_name})",
        )
        alloc = OrderBatchAllocation(
            order_id=order.id,
            order_item_id=order_item.id,
            batch_id=batch.id,
            quantity=take,
            status=AllocationStatus.RESERVED,
            reserved_movement_id=movement.id,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(alloc)
        db.flush()
        allocations.append(alloc)
        remaining = _qty(remaining - take)

    if remaining > 0:
        # Should not happen because we checked totals, but keeps invariant safe under races.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient inventory to reserve for {order_item.product_name} ({order_item.grade}). Short by {remaining} {order_item.unit}.",
        )
    return allocations


def _attach_allocation_batch_numbers(db: Session, order: Order) -> Order:
    batch_ids = [a.batch_id for item in order.items for a in item.allocations]
    if batch_ids:
        nums = dict(
            db.execute(
                select(InventoryBatch.id, InventoryBatch.batch_number).where(InventoryBatch.id.in_(set(batch_ids)))
            ).all()
        )
        for item in order.items:
            for a in item.allocations:
                a.batch_number = nums.get(a.batch_id)  # type: ignore[attr-defined]
    return order


def get_order_by_quotation_id_or_404(db: Session, quotation_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations), joinedload(Order.quotation))
        .where(Order.quotation_id == quotation_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found for quotation.")
    return _attach_allocation_batch_numbers(db, order)


def get_order_or_404(db: Session, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations), joinedload(Order.quotation))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return _attach_allocation_batch_numbers(db, order)


def accept_quotation(db: Session, quotation_id: int, *, customer_profile_id: int | None = None) -> tuple[Quotation, Order]:
    """
    Accept a QUOTED quotation and create an order with real inventory batch reservations.
    - Validates status/expiry and inventory availability.
    - Allocates quantity from actual OPEN batches (FIFO) and creates RESERVE movements.
    - Links allocations to order items for traceability.
    - Uses a single DB transaction to avoid partial state / double reservation.
    """
    quotation = (
        db.query(Quotation)
        .options(joinedload(Quotation.items), joinedload(Quotation.order))
        .filter(Quotation.id == quotation_id)
        .first()
    )
    if not quotation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    if customer_profile_id is not None and quotation.customer_profile_id != customer_profile_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quotation not found.")
    _maybe_expire(quotation)
    if quotation.order is not None or quotation.status == QuotationStatus.ACCEPTED:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Quotation has already been accepted.")
    if quotation.status != QuotationStatus.QUOTED:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only QUOTED quotations can be accepted. Current status: {quotation.status.value}.",
        )
    if quotation.valid_until is not None and quotation.valid_until < _utcnow():
        quotation.status = QuotationStatus.EXPIRED
        quotation.updated_at = _utcnow()
        db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Quotation has expired and cannot be accepted.")
    if quotation.subtotal_amount is None or any(item.unit_price is None or item.line_total is None for item in quotation.items):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quotation is missing pricing and cannot be accepted.",
        )

    required_by_product: dict[int, Decimal] = {}
    for item in quotation.items:
        required_by_product[item.product_id] = required_by_product.get(item.product_id, Decimal("0.000")) + _qty(item.requested_quantity)

    shortages: list[str] = []
    for product_id, required in required_by_product.items():
        available = _available_stock_for_product(db, product_id)
        if required > available:
            product = db.get(Product, product_id)
            name = product.name if product else f"Product {product_id}"
            shortages.append(f"{name}: required {required}, available {available}")
    if shortages:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Insufficient inventory to confirm order. " + "; ".join(shortages),
        )

    order = Order(
        order_number=_next_order_number(db),
        quotation_id=quotation.id,
        status=OrderStatus.RESERVED,
        currency=quotation.currency,
        total_amount=_money(quotation.subtotal_amount),
        notes=f"Created from quotation {quotation.quote_number}",
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(order)
    db.flush()

    for item in quotation.items:
        order_item = OrderItem(
            order_id=order.id,
            product_id=item.product_id,
            product_name=item.product_name,
            category=item.category,
            grade=item.grade,
            diameter=item.diameter,
            length=item.length,
            shape=item.shape,
            finish=item.finish,
            dimensions=item.dimensions,
            unit=item.unit,
            quantity=_qty(item.requested_quantity),
            unit_price=_money(item.unit_price),  # type: ignore[arg-type]
            line_total=_money(item.line_total),  # type: ignore[arg-type]
        )
        db.add(order_item)
        db.flush()
        _reserve_stock_for_order_item(db, order=order, order_item=order_item)

    quotation.status = QuotationStatus.ACCEPTED
    quotation.decided_at = _utcnow()
    quotation.updated_at = _utcnow()

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quotation has already been accepted or order could not be created.",
        )

    quotation = get_quotation_or_404(db, quotation.id)
    order = get_order_by_quotation_id_or_404(db, quotation.id)
    return quotation, order


def cancel_order(db: Session, order_id: int) -> Order:
    """Cancel a RESERVED order and release all reserved batch allocations (with movement history)."""
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations))
        .where(Order.id == order_id)
        .with_for_update()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == OrderStatus.CANCELLED:
        return get_order_or_404(db, order.id)
    if order.status not in (OrderStatus.RESERVED, OrderStatus.CONFIRMED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only RESERVED orders can be cancelled. Current status: {order.status.value}.",
        )

    # Release each reserved allocation with a recorded RELEASE movement.
    allocs = list(
        db.scalars(
            select(OrderBatchAllocation)
            .where(OrderBatchAllocation.order_id == order.id, OrderBatchAllocation.status == AllocationStatus.RESERVED)
            .order_by(OrderBatchAllocation.id.asc())
        ).all()
    )
    for alloc in allocs:
        batch = db.scalar(select(InventoryBatch).where(InventoryBatch.id == alloc.batch_id).with_for_update())
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Batch {alloc.batch_id} not found for allocation.")
        movement = _record_movement_no_commit(
            db,
            batch=batch,
            movement_type=MovementType.RELEASE,
            quantity=_qty(alloc.quantity),
            reference=order.order_number,
            notes=f"Released reservation for cancelled order {order.order_number}",
        )
        alloc.status = AllocationStatus.RELEASED
        alloc.released_movement_id = movement.id
        alloc.updated_at = _utcnow()
        db.add(alloc)

    order.status = OrderStatus.CANCELLED
    order.updated_at = _utcnow()
    db.add(order)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not cancel order due to a conflict.")
    return get_order_or_404(db, order.id)


def dispatch_order(db: Session, order_id: int) -> Order:
    """Dispatch a RESERVED order: convert reserved allocations into issued stock (movement history recorded)."""
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations))
        .where(Order.id == order_id)
        .with_for_update()
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status == OrderStatus.DISPATCHED:
        return get_order_or_404(db, order.id)
    if order.status not in (OrderStatus.RESERVED, OrderStatus.CONFIRMED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only RESERVED orders can be dispatched. Current status: {order.status.value}.",
        )

    allocs = list(
        db.scalars(
            select(OrderBatchAllocation)
            .where(OrderBatchAllocation.order_id == order.id, OrderBatchAllocation.status == AllocationStatus.RESERVED)
            .order_by(OrderBatchAllocation.id.asc())
        ).all()
    )
    if not allocs:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order has no reserved allocations to dispatch.")

    for alloc in allocs:
        batch = db.scalar(select(InventoryBatch).where(InventoryBatch.id == alloc.batch_id).with_for_update())
        if not batch:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Batch {alloc.batch_id} not found for allocation.")
        movement = _record_movement_no_commit(
            db,
            batch=batch,
            movement_type=MovementType.DISPATCH,
            quantity=_qty(alloc.quantity),
            reference=order.order_number,
            notes=f"Dispatched reserved stock for order {order.order_number}",
        )
        alloc.status = AllocationStatus.ISSUED
        alloc.issued_movement_id = movement.id
        alloc.updated_at = _utcnow()
        db.add(alloc)

    order.status = OrderStatus.DISPATCHED
    order.updated_at = _utcnow()
    db.add(order)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Could not dispatch order due to a conflict.")
    return get_order_or_404(db, order.id)



def list_orders(db: Session, *, customer_profile_id: int | None = None) -> list[Order]:
    stmt = (
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations), joinedload(Order.quotation))
        .order_by(Order.created_at.desc(), Order.id.desc())
    )
    if customer_profile_id is not None:
        stmt = stmt.join(Quotation, Order.quotation_id == Quotation.id).where(
            Quotation.customer_profile_id == customer_profile_id
        )
    orders = list(db.scalars(stmt).unique().all())
    for order in orders:
        _attach_allocation_batch_numbers(db, order)
    return orders
