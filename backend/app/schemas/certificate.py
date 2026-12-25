from datetime import datetime
from pydantic import BaseModel, ConfigDict

class CertificateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    certificate_number: str
    order_id: int
    customer_profile_id: int | None = None
    buyer_name: str
    buyer_company: str | None = None
    product_summary: str
    grade_summary: str
    shape_summary: str | None = None
    finish_summary: str | None = None
    dimensions_summary: str | None = None
    batch_numbers: str
    total_quantity: str
    unit: str
    order_number: str
    purchase_date: datetime
    pdf_filename: str
    created_at: datetime
