from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.quotation import AllocationStatus, OrderStatus, QuotationStatus


# ---- Request creation (buyer) ----

class QuotationItemRequest(BaseModel):
    product_id: int = Field(gt=0)
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=3)


class QuotationCreate(BaseModel):
    buyer_name: str = Field(min_length=1, max_length=200)
    buyer_company: str | None = Field(default=None, max_length=200)
    buyer_email: str = Field(min_length=3, max_length=200)
    buyer_phone: str | None = Field(default=None, max_length=50)
    notes: str | None = None
    items: list[QuotationItemRequest] = Field(min_length=1)

    @field_validator("buyer_email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("A valid email address is required.")
        return v


# ---- Admin pricing ----

class QuotationItemPrice(BaseModel):
    item_id: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)


class QuotationQuoteRequest(BaseModel):
    valid_until: datetime
    admin_notes: str | None = None
    items: list[QuotationItemPrice] = Field(min_length=1)


# ---- Responses ----

class QuotationItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quotation_id: int
    product_id: int
    product_name: str
    category: str
    grade: str
    diameter: str | None
    length: str | None
    shape: str | None = None
    finish: str | None = None
    dimensions: str | None = None
    unit: str
    requested_quantity: Decimal
    unit_price: Decimal | None
    line_total: Decimal | None


class OrderAllocationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch_id: int
    batch_number: str | None = None
    quantity: Decimal
    status: AllocationStatus
    reserved_movement_id: int | None = None
    released_movement_id: int | None = None
    issued_movement_id: int | None = None


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    product_id: int
    product_name: str
    category: str
    grade: str
    shape: str | None = None
    finish: str | None = None
    dimensions: str | None = None
    unit: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    allocations: list[OrderAllocationRead] = []


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    quotation_id: int
    status: OrderStatus | str
    currency: str
    total_amount: Decimal
    notes: str | None
    created_at: datetime
    updated_at: datetime | None = None
    items: list[OrderItemRead] = []


class QuotationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quote_number: str
    customer_profile_id: int | None = None
    buyer_name: str
    buyer_company: str | None
    buyer_email: str
    buyer_phone: str | None
    status: QuotationStatus
    currency: str
    subtotal_amount: Decimal | None
    valid_until: datetime | None
    notes: str | None
    admin_notes: str | None
    created_at: datetime
    updated_at: datetime
    quoted_at: datetime | None
    decided_at: datetime | None
    items: list[QuotationItemRead] = []
    order: OrderRead | None = None


class QuotationAcceptResponse(BaseModel):
    quotation: QuotationRead
    order: OrderRead
