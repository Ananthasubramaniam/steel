from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import io
import logging
from pathlib import Path
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.certificate import Certificate
from app.models.quotation import Order, OrderItem, Quotation
from app.models.user import CustomerProfile
from app.services import traceability as trace_service
from app.services.storage import get_storage

logger = logging.getLogger(__name__)

CERT_PREFIX = "certificates"
QR_EXPLANATION_LINES = (
    "Scan this QR code to view all",
    "certifications and supporting",
    "documents associated with the",
    "purchased steel.",
)


def _cert_key(pdf_filename: str) -> str:
    return f"{CERT_PREFIX}/{pdf_filename}"


def _public_base_url() -> str:
    """Prefer PUBLIC_BASE_URL; fall back to the deployed CORS origin when unset."""
    configured = settings.public_base_url.rstrip("/")
    if configured and not any(local in configured for local in ("localhost", "127.0.0.1")):
        return configured
    for origin in settings.cors_origin_list:
        if not any(local in origin for local in ("localhost", "127.0.0.1")):
            return origin.rstrip("/")
    return configured


def _register_unicode_fonts() -> str | None:
    """Register a bundled TTF that supports the INR sign (₹) for ReportLab."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font_name = "TBI-Unicode"
    if font_name in pdfmetrics.getRegisteredFontNames():
        return font_name
    assets = Path(__file__).resolve().parents[1] / "assets"
    try:
        pdfmetrics.registerFont(TTFont(font_name, str(assets / "DejaVuSans-Subset.ttf")))
        return font_name
    except Exception as exc:  # pragma: no cover - fallback keeps PDF generation alive
        logger.warning("Unicode certificate font unavailable: %s", exc)
        return None


def _format_inr(amount: Decimal | None) -> str:
    """Format an amount using Indian digit grouping, e.g. ₹1,25,000.00."""
    if amount is None:
        return "N/A"
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    negative = value < 0
    digits = f"{abs(value):.2f}"
    whole, frac = digits.split(".")
    if len(whole) > 3:
        tail = whole[-3:]
        rest = whole[:-3]
        groups = []
        while rest:
            groups.append(rest[-2:])
            rest = rest[:-2]
        whole = ",".join(reversed(groups)) + "," + tail
    return f"{'-' if negative else ''}₹{whole}.{frac}"


def _order_total_amount(order: Order) -> Decimal | None:
    """Authoritative order total; fall back to summing order items."""
    if order.total_amount is not None:
        return Decimal(str(order.total_amount))
    if not order.items:
        return None
    total = Decimal("0")
    for item in order.items:
        if item.line_total is not None:
            total += Decimal(str(item.line_total))
        elif item.quantity is not None and item.unit_price is not None:
            total += Decimal(str(item.quantity)) * Decimal(str(item.unit_price))
    return total


def _formatted_order_amount(db: Session, cert: Certificate) -> str:
    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items))
        .where(Order.id == cert.order_id)
    )
    return _format_inr(_order_total_amount(order)) if order else "N/A"


def certificate_pdf_bytes(cert: Certificate, db: Session | None = None) -> bytes:
    try:
        return get_storage().get_bytes(_cert_key(cert.pdf_filename))
    except Exception as exc:
        # Serverless deployments may have ephemeral or unavailable document storage.
        # Regenerate from the persisted certificate + order (never modifying either).
        if db is None:
            raise
        logger.warning("Regenerating certificate %s PDF from database: %s", cert.certificate_number, exc)
        return _render_certificate_pdf_bytes(cert, _formatted_order_amount(db, cert))


def _next_certificate_number(db: Session) -> str:
    year = datetime.utcnow().year
    count = db.scalar(select(func_count()).select_from(Certificate)) or 0
    return f"CERT-{year}-{int(count) + 1:05d}"


def func_count():
    from sqlalchemy import func
    return func.count()


def generate_certificate_for_order(db: Session, order_id: int) -> Certificate:
    existing = db.scalar(select(Certificate).where(Certificate.order_id == order_id))
    if existing:
        return existing

    order = db.scalar(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.allocations), joinedload(Order.quotation))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    quotation: Quotation | None = order.quotation
    if not quotation:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Order is missing quotation link.")

    profile = None
    if quotation.customer_profile_id:
        profile = db.get(CustomerProfile, quotation.customer_profile_id)

    # Collect batch numbers from allocations (traceable)
    batch_numbers = []
    for item in order.items:
        for alloc in item.allocations:
            # batch_number may be attached dynamically in some queries; fetch if missing
            bn = getattr(alloc, "batch_number", None)
            if not bn and getattr(alloc, "batch", None) is not None:
                bn = alloc.batch.batch_number
            if not bn:
                # fallback lookup
                from app.models.inventory import InventoryBatch
                b = db.get(InventoryBatch, alloc.batch_id)
                bn = b.batch_number if b else str(alloc.batch_id)
            batch_numbers.append(bn)
    batch_numbers = sorted(set(batch_numbers)) or ["N/A"]

    product_summary = "; ".join(sorted({f"{it.product_name}" for it in order.items})) or "Steel products"
    grade_summary = "; ".join(sorted({f"{it.grade}" for it in order.items})) or "N/A"
    shape_summary = "; ".join(sorted({it.shape for it in order.items if it.shape})) or None
    finish_summary = "; ".join(sorted({it.finish for it in order.items if it.finish})) or None
    dimensions_summary = "; ".join(sorted({it.dimensions for it in order.items if it.dimensions})) or None
    total_qty = sum((float(it.quantity) for it in order.items), 0.0)
    unit = order.items[0].unit if order.items else "MT"

    cert_number = _next_certificate_number(db)
    # ensure uniqueness in race
    for _ in range(5):
        if not db.scalar(select(Certificate.id).where(Certificate.certificate_number == cert_number)):
            break
        cert_number = f"CERT-{datetime.utcnow().year}-{uuid.uuid4().hex[:6].upper()}"

    pdf_name = f"{cert_number}.pdf"
    cert = Certificate(
        certificate_number=cert_number,
        order_id=order.id,
        customer_profile_id=quotation.customer_profile_id,
        buyer_name=quotation.buyer_name,
        buyer_company=quotation.buyer_company,
        product_summary=product_summary[:500],
        grade_summary=grade_summary[:200],
        shape_summary=shape_summary[:200] if shape_summary else None,
        finish_summary=finish_summary[:200] if finish_summary else None,
        dimensions_summary=dimensions_summary[:300] if dimensions_summary else None,
        batch_numbers=", ".join(batch_numbers)[:500],
        total_quantity=f"{total_qty:.3f}".rstrip('0').rstrip('.'),
        unit=unit,
        order_number=order.order_number,
        purchase_date=order.created_at or datetime.utcnow(),
        pdf_filename=pdf_name,
    )
    db.add(cert)
    db.commit()
    db.refresh(cert)

    # Generate PDF after row exists (contains cert number / QR target / order amount)
    amount_text = _format_inr(_order_total_amount(order))
    pdf_bytes = _render_certificate_pdf_bytes(cert, amount_text)
    try:
        get_storage().put_bytes(_cert_key(cert.pdf_filename), pdf_bytes, "application/pdf")
    except Exception as exc:
        logger.warning("Could not persist certificate PDF %s: %s", cert.pdf_filename, exc)
    return cert


def _render_certificate_pdf_bytes(cert: Certificate, amount_text: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    # Header
    c.setFillColor(colors.HexColor("#0f2740"))
    c.rect(0, h - 28*mm, w, 28*mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20*mm, h - 14*mm, "THIRUPATHY BRIGHT INDUSTRIES")
    c.setFont("Helvetica", 9)
    c.drawString(20*mm, h - 20*mm, "B2B Steel Procurement | Certificate of Purchase (Digital)")
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(w - 20*mm, h - 15*mm, cert.certificate_number)

    # Title
    c.setFillColor(colors.HexColor("#111827"))
    c.setFont("Helvetica-Bold", 18)
    c.drawString(20*mm, h - 45*mm, "Certificate of Purchase")
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor("#4b5563"))
    c.drawString(20*mm, h - 52*mm, "This document confirms a recorded steel purchase order in the TBI system.")

    # Body box (extended to accommodate the purchase amount and QR explanation)
    y = h - 65*mm
    box_height = 142*mm
    c.setStrokeColor(colors.HexColor("#d1d5db"))
    c.setFillColor(colors.white)
    c.roundRect(20*mm, y - box_height, w - 40*mm, box_height, 4*mm, fill=0, stroke=1)

    unicode_font = _register_unicode_fonts()

    def row(label, value, yy, value_font=None):
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.HexColor("#374151"))
        c.drawString(26*mm, yy, label)
        c.setFont(value_font or "Helvetica", 10)
        c.setFillColor(colors.HexColor("#111827"))
        c.drawString(70*mm, yy, str(value)[:90])

    row("Certificate ID", cert.certificate_number, y - 12*mm)
    row("Buyer", cert.buyer_name, y - 22*mm)
    row("Company", cert.buyer_company or "-", y - 32*mm)
    row("Product", cert.product_summary, y - 42*mm)
    row("Grade", cert.grade_summary, y - 52*mm)
    row("Shape / Finish", " / ".join(filter(None, (cert.shape_summary, cert.finish_summary))) or "-", y - 62*mm)
    row("Dimensions", cert.dimensions_summary or "-", y - 72*mm)
    row("Batch Number(s)", cert.batch_numbers, y - 82*mm)
    row("Quantity", f"{cert.total_quantity} {cert.unit}", y - 92*mm)
    row("Order ID / Date", f"{cert.order_number} / {cert.purchase_date.strftime('%d %b %Y')}", y - 102*mm)
    row("Purchased amount", amount_text, y - 112*mm, value_font=unicode_font)

    # QR and its explanation directly underneath
    verify_url = f"{_public_base_url()}/verify/{cert.certificate_number}"
    qr_png = trace_service.generate_qr_png_bytes(verify_url)
    img = ImageReader(io.BytesIO(qr_png))
    c.drawImage(img, w - 60*mm, y - 118*mm, 32*mm, 32*mm, preserveAspectRatio=True, mask='auto')
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#4b5563"))
    for idx, line in enumerate(QR_EXPLANATION_LINES):
        c.drawCentredString(w - 44*mm, y - (122 + idx * 3.8)*mm, line)

    # Footer
    c.setStrokeColor(colors.HexColor("#e5e7eb"))
    c.line(20*mm, 25*mm, w - 20*mm, 25*mm)
    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#6b7280"))
    c.drawString(20*mm, 18*mm, "Digitally generated record. No blockchain claim. For verification, use the QR code or the public verification page.")
    c.drawRightString(w - 20*mm, 18*mm, f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")

    c.showPage()
    c.save()
    return buf.getvalue()


def list_certificates(db: Session, *, customer_profile_id: int | None = None) -> list[Certificate]:
    stmt = select(Certificate).order_by(Certificate.created_at.desc(), Certificate.id.desc())
    if customer_profile_id is not None:
        stmt = stmt.where(Certificate.customer_profile_id == customer_profile_id)
    return list(db.scalars(stmt).all())


def get_certificate_or_404(db: Session, certificate_id: int) -> Certificate:
    cert = db.get(Certificate, certificate_id)
    if not cert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found.")
    return cert


def public_verify(db: Session, certificate_number: str) -> dict:
    cert = db.scalar(select(Certificate).where(Certificate.certificate_number == certificate_number.strip().upper()))
    if not cert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Certificate not found.")
    # Public-safe batch info, reusing the existing traceability schema.
    from app.models.inventory import InventoryBatch
    from app.models.quotation import OrderBatchAllocation
    batch_ids = list(db.scalars(
        select(OrderBatchAllocation.batch_id).where(OrderBatchAllocation.order_id == cert.order_id)
    ).all())
    batches = []
    for b in db.scalars(select(InventoryBatch).where(InventoryBatch.id.in_(set(batch_ids)))).all():
        batches.append({
            "batch_number": b.batch_number,
            "traceability_code": b.traceability_code,
            "product_name": b.product.name,
            "grade": b.product.grade,
            "quantity": str(b.received_quantity),
            "unit": b.unit,
            "verification_path": f"/trace/{b.traceability_code}",
        })
    # Public-safe payload only (no email/phone/address/internal notes)
    return {
        "certificate_number": cert.certificate_number,
        "buyer_name": cert.buyer_name,
        "buyer_company": cert.buyer_company,
        "product_summary": cert.product_summary,
        "grade_summary": cert.grade_summary,
        "shape_summary": cert.shape_summary,
        "finish_summary": cert.finish_summary,
        "dimensions_summary": cert.dimensions_summary,
        "batch_numbers": cert.batch_numbers,
        "batches": batches,
        "total_quantity": cert.total_quantity,
        "unit": cert.unit,
        "order_number": cert.order_number,
        "purchase_date": cert.purchase_date.isoformat(),
        "manufacturer": "Thirupathy Bright Industries (TBI)",
        "status": "VALID",
        "verification_method": "Conventional digital record (no blockchain)",
    }