from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.inventory import BatchStatus, MovementType


# ---- Products ----

class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    grade: str = Field(min_length=1, max_length=100)
    diameter: str | None = Field(default=None, max_length=50)
    length: str | None = Field(default=None, max_length=50)
    unit: str = Field(default="MT", min_length=1, max_length=20)
    description: str | None = None
    shape: str | None = Field(default=None, max_length=80)
    finish: str | None = Field(default=None, max_length=80)
    grade_family: str | None = Field(default=None, max_length=100)
    dimensions: str | None = Field(default=None, max_length=120)
    size_range: str | None = Field(default=None, max_length=160)
    tolerance: str | None = Field(default=None, max_length=160)
    processing: str | None = Field(default=None, max_length=240)
    min_order_quantity: str | None = Field(default=None, max_length=120)
    image_key: str | None = Field(default=None, max_length=80)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    grade: str | None = Field(default=None, min_length=1, max_length=100)
    diameter: str | None = Field(default=None, max_length=50)
    length: str | None = Field(default=None, max_length=50)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    description: str | None = None
    shape: str | None = Field(default=None, max_length=80)
    finish: str | None = Field(default=None, max_length=80)
    grade_family: str | None = Field(default=None, max_length=100)
    dimensions: str | None = Field(default=None, max_length=120)
    size_range: str | None = Field(default=None, max_length=160)
    tolerance: str | None = Field(default=None, max_length=160)
    processing: str | None = Field(default=None, max_length=240)
    min_order_quantity: str | None = Field(default=None, max_length=120)
    image_key: str | None = Field(default=None, max_length=80)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    grade: str
    diameter: str | None
    length: str | None
    unit: str
    description: str | None
    shape: str | None = None
    finish: str | None = None
    grade_family: str | None = None
    dimensions: str | None = None
    size_range: str | None = None
    tolerance: str | None = None
    processing: str | None = None
    min_order_quantity: str | None = None
    image_key: str | None = None
    created_at: datetime
    available_quantity: Decimal = Decimal("0.000")


# ---- Warehouses ----

class WarehouseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)


class WarehouseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    created_at: datetime


# ---- Batches ----

class InventoryBatchCreate(BaseModel):
    batch_number: str = Field(min_length=1, max_length=100)
    product_id: int = Field(gt=0)
    warehouse_id: int = Field(gt=0)
    received_quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    unit: str = Field(default="MT", min_length=1, max_length=20)
    received_at: datetime | None = None
    notes: str | None = None


class ProductSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    grade: str
    diameter: str | None
    length: str | None
    unit: str
    shape: str | None = None
    finish: str | None = None
    grade_family: str | None = None
    dimensions: str | None = None
    size_range: str | None = None
    tolerance: str | None = None
    processing: str | None = None
    min_order_quantity: str | None = None
    image_key: str | None = None


class WarehouseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str


class BatchDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int
    document_type: str
    original_filename: str
    content_type: str
    size_bytes: int
    notes: str | None
    uploaded_at: datetime


class InventoryBatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_number: str
    traceability_code: str | None = None
    product_id: int
    warehouse_id: int
    received_quantity: Decimal
    available_quantity: Decimal
    reserved_quantity: Decimal
    unit: str
    received_at: datetime
    status: BatchStatus
    product: ProductSummary
    warehouse: WarehouseSummary


# ---- Stock movements ----

class StockMovementCreate(BaseModel):
    batch_id: int = Field(gt=0)
    movement_type: MovementType
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    reference: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int
    movement_type: MovementType
    quantity: Decimal
    reference: str | None
    notes: str | None
    created_at: datetime
    batch_number: str | None = None
