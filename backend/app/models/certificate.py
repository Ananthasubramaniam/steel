from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Certificate(Base):
    """Conventional digital Certificate of Purchase (blockchain-ready by design, not blockchain-backed)."""
    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("certificate_number", name="uq_certificates_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    certificate_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, unique=True, index=True)
    customer_profile_id: Mapped[int | None] = mapped_column(ForeignKey("customer_profiles.id"), nullable=True, index=True)

    # Snapshots for stable verification/display
    buyer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    buyer_company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    product_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    grade_summary: Mapped[str] = mapped_column(String(200), nullable=False)
    shape_summary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    finish_summary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    dimensions_summary: Mapped[str | None] = mapped_column(String(300), nullable=True)
    batch_numbers: Mapped[str] = mapped_column(String(500), nullable=False)
    total_quantity: Mapped[str] = mapped_column(String(50), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="MT")
    order_number: Mapped[str] = mapped_column(String(50), nullable=False)
    purchase_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    pdf_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    order = relationship("Order")
    customer_profile = relationship("CustomerProfile")
