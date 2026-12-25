import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def _new_traceability_code() -> str:
    # Short unique public identifier (not a secret; used for QR/verification URL).
    return uuid.uuid4().hex[:16].upper()


class BatchStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class MovementType(str, enum.Enum):
    RECEIPT = "RECEIPT"  # stock received into available
    ISSUE = "ISSUE"  # stock issued/dispatched from available
    RESERVE = "RESERVE"  # move available -> reserved
    RELEASE = "RELEASE"  # move reserved -> available
    DISPATCH = "DISPATCH"  # convert reserved -> issued/dispatched (reduces reserved)
    ADJUSTMENT_IN = "ADJUSTMENT_IN"  # manual increase to available
    ADJUSTMENT_OUT = "ADJUSTMENT_OUT"  # manual decrease from available


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    grade: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    diameter: Mapped[str | None] = mapped_column(String(50), nullable=True)
    length: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="MT")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    shape: Mapped[str | None] = mapped_column(String(80), nullable=True)
    finish: Mapped[str | None] = mapped_column(String(80), nullable=True)
    grade_family: Mapped[str | None] = mapped_column(String(100), nullable=True)
    dimensions: Mapped[str | None] = mapped_column(String(120), nullable=True)
    size_range: Mapped[str | None] = mapped_column(String(160), nullable=True)
    tolerance: Mapped[str | None] = mapped_column(String(160), nullable=True)
    processing: Mapped[str | None] = mapped_column(String(240), nullable=True)
    min_order_quantity: Mapped[str | None] = mapped_column(String(120), nullable=True)
    image_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    batches: Mapped[list["InventoryBatch"]] = relationship(back_populates="product")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    batches: Mapped[list["InventoryBatch"]] = relationship(back_populates="warehouse")


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        UniqueConstraint("batch_number", name="uq_inventory_batches_batch_number"),
        UniqueConstraint("traceability_code", name="uq_inventory_batches_traceability_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    traceability_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default=_new_traceability_code)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False, index=True)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id"), nullable=False, index=True)
    received_quantity: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    available_quantity: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    reserved_quantity: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False, default=0)
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="MT")
    received_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    status: Mapped[BatchStatus] = mapped_column(
        Enum(BatchStatus, name="batch_status"), nullable=False, default=BatchStatus.OPEN
    )

    product: Mapped[Product] = relationship(back_populates="batches")
    warehouse: Mapped[Warehouse] = relationship(back_populates="batches")
    movements: Mapped[list["StockMovement"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan"
    )
    documents: Mapped[list["BatchDocument"]] = relationship(
        back_populates="batch", cascade="all, delete-orphan", order_by="BatchDocument.id.desc()"
    )


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), nullable=False, index=True)
    movement_type: Mapped[MovementType] = mapped_column(
        Enum(MovementType, name="movement_type"), nullable=False
    )
    quantity: Mapped[float] = mapped_column(Numeric(14, 3), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    batch: Mapped[InventoryBatch] = relationship(back_populates="movements")


class BatchDocument(Base):
    __tablename__ = "batch_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("inventory_batches.id"), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(50), nullable=False, default="MTC")
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    batch: Mapped[InventoryBatch] = relationship(back_populates="documents")
