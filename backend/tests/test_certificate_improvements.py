"""Tests for certificate PDF download resilience, QR explanation and INR amount.

Run with: python -m unittest discover -s tests -v
Uses an isolated copy of steel.db so existing records are preserved.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config

BACKEND_DIR = Path(__file__).resolve().parents[1]
DB_SOURCE = BACKEND_DIR / "steel.db"


class CertificateImprovementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="steel_cert_tests_"))
        db_path = cls.tmp / "test.db"
        shutil.copy(DB_SOURCE, db_path)
        os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        os.environ["UPLOAD_DIR"] = str(cls.tmp / "uploads")
        command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

        from fastapi.testclient import TestClient
        from app.main import app

        cls.client_ctx = TestClient(app)
        cls.c = cls.client_ctx.__enter__()
        cls.ah = {"Authorization": "Bearer " + cls.c.post(
            "/api/v1/auth/login", json={"email": "admin@tbi.com", "password": "Admin@123"}
        ).json()["access_token"]}
        cls.ch = {"Authorization": "Bearer " + cls.c.post(
            "/api/v1/auth/login", json={"email": "buyer@acme.com", "password": "Customer@123"}
        ).json()["access_token"]}

        product = cls.c.get("/api/v1/products", headers=cls.ah).json()[0]
        rfq = cls.c.post(
            "/api/v1/quotations",
            headers=cls.ch,
            json={
                "buyer_name": "Cert Test Buyer",
                "buyer_email": "buyer@acme.com",
                "items": [{"product_id": product["id"], "quantity": 6}],
            },
        ).json()
        cls.c.post(
            f"/api/v1/quotations/{rfq['id']}/quote",
            headers=cls.ah,
            json={"valid_until": "2030-01-01T00:00:00", "items": [{"item_id": rfq["items"][0]["id"], "unit_price": 51000}]},
        )
        cls.order = cls.c.post(f"/api/v1/quotations/{rfq['id']}/accept", headers=cls.ch).json()["order"]
        cls.cert = next(
            cert for cert in cls.c.get("/api/v1/certificates", headers=cls.ch).json()
            if cert["order_id"] == cls.order["id"]
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_ctx.__exit__(None, None, None)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_inr_formatting_and_order_total_source(self) -> None:
        from app.core.db import SessionLocal
        from app.models.quotation import Order, OrderItem
        from app.services.certificate import _format_inr, _order_total_amount

        self.assertEqual(_format_inr(Decimal("125000")), "₹1,25,000.00")
        self.assertEqual(_format_inr(Decimal("306000.00")), "₹3,06,000.00")
        self.assertEqual(_format_inr(Decimal("1000.5")), "₹1,000.50")
        self.assertEqual(_format_inr(None), "N/A")

        with SessionLocal() as db:
            order = db.get(Order, self.order["id"])
            self.assertEqual(_format_inr(_order_total_amount(order)), "₹3,06,000.00")
            # Authoritative order total wins even if order items differ.
            order.total_amount = Decimal("299999.00")
            self.assertEqual(_format_inr(_order_total_amount(order)), "₹2,99,999.00")
            # Falls back to order items when total is missing.
            order.total_amount = None
            self.assertEqual(_format_inr(_order_total_amount(order)), "₹3,06,000.00")
            self.assertIsInstance(order.items[0], OrderItem)
            db.rollback()

    def test_02_customer_pdf_download_headers_and_content(self) -> None:
        res = self.c.get(f"/api/v1/certificates/{self.cert['id']}/download", headers=self.ch)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("application/pdf"))
        self.assertIn("attachment", res.headers["content-disposition"])
        self.assertIn(f"{self.cert['certificate_number']}.pdf", res.headers["content-disposition"])
        self.assertEqual(res.content[:4], b"%PDF")
        self.assertGreater(len(res.content), 1000)

    def test_03_download_survives_unavailable_storage(self) -> None:
        from app.services import certificate as certificate_service

        with patch.object(certificate_service, "get_storage", side_effect=RuntimeError("S3_BUCKET is required")):
            res = self.c.get(f"/api/v1/certificates/{self.cert['id']}/download", headers=self.ch)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("application/pdf"))
        self.assertIn(f"{self.cert['certificate_number']}.pdf", res.headers["content-disposition"])
        self.assertEqual(res.content[:4], b"%PDF")

    def test_04_other_customer_cannot_download(self) -> None:
        reg = self.c.post(
            "/api/v1/auth/register",
            json={"full_name": "Other Buyer", "email": "other-cert@buyer.com", "password": "Secret123"},
        ).json()
        other = {"Authorization": "Bearer " + reg["access_token"]}
        self.assertEqual(self.c.get(f"/api/v1/certificates/{self.cert['id']}/download", headers=other).status_code, 404)


if __name__ == "__main__":
    unittest.main()
