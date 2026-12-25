"""End-to-end API tests for RBAC and the complete certificate demo workflow.

Run with: python -m unittest discover -s tests -v
Tests run against an isolated copy of steel.db so existing records are preserved.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from alembic import command
from alembic.config import Config

BACKEND_DIR = Path(__file__).resolve().parents[1]
DB_SOURCE = BACKEND_DIR / "steel.db"


class DemoWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="steel_api_tests_"))
        db_path = cls.tmp / "test.db"
        shutil.copy(DB_SOURCE, db_path)
        os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        os.environ["UPLOAD_DIR"] = str(cls.tmp / "uploads")
        command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")

        from fastapi.testclient import TestClient
        from app.main import app

        cls.client_ctx = TestClient(app)
        cls.c = cls.client_ctx.__enter__()

        cls.admin_token = cls.c.post(
            "/api/v1/auth/login", json={"email": "admin@tbi.com", "password": "Admin@123"}
        ).json()["access_token"]
        cls.customer_token = cls.c.post(
            "/api/v1/auth/login", json={"email": "buyer@acme.com", "password": "Customer@123"}
        ).json()["access_token"]
        cls.ah = {"Authorization": f"Bearer {cls.admin_token}"}
        cls.ch = {"Authorization": f"Bearer {cls.customer_token}"}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client_ctx.__exit__(None, None, None)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_rbac_admin_routes_blocked_for_customers(self) -> None:
        first_quote = self.c.get("/api/v1/quotations", headers=self.ah).json()[0]
        cases = [
            ("GET", "/api/v1/customers", None),
            ("POST", "/api/v1/products", {"name": "X", "category": "Y", "grade": "Z"}),
            ("PATCH", "/api/v1/products/1", {"finish": "Bright (Cold Drawn)"}),
            ("POST", "/api/v1/warehouses", {"name": "X", "location": "Y"}),
            ("POST", "/api/v1/inventory/batches", {"batch_number": "X", "product_id": 1, "warehouse_id": 1, "received_quantity": 1}),
            ("GET", "/api/v1/inventory/movements", None),
            ("POST", "/api/v1/inventory/movements", {"batch_id": 1, "movement_type": "RECEIPT", "quantity": 1}),
            ("POST", f"/api/v1/quotations/{first_quote['id']}/quote", {"valid_until": "2030-01-01T00:00:00", "items": []}),
            ("POST", "/api/v1/orders/1/cancel", {}),
            ("POST", "/api/v1/orders/1/dispatch", {}),
            ("POST", "/api/v1/inventory/batches/1/documents", {}),
            ("GET", "/api/v1/inventory/batches/1/documents/1", None),
        ]
        for method, path, body in cases:
            with self.subTest(method=method, path=path):
                res = self.c.request(method, path, headers=self.ch, json=body)
                self.assertIn(res.status_code, (401, 403))
        self.assertEqual(self.c.get("/api/v1/quotations").status_code, 401)

    def test_02_full_demo_journey(self) -> None:
        # Admin adds product + batch
        product = self.c.post(
            "/api/v1/products",
            headers=self.ah,
            json={
                "name": "Test bright round bar",
                "category": "Round Bars",
                "shape": "Round Bars",
                "finish": "Bright (Cold Drawn)",
                "grade_family": "Mild Steel",
                "grade": "C45",
                "dimensions": "16 mm",
                "size_range": "3 – 101.6 mm",
                "diameter": "16mm",
                "unit": "MT",
            },
        ).json()
        self.assertEqual(product["shape"], "Round Bars")
        self.assertEqual(product["finish"], "Bright (Cold Drawn)")
        updated = self.c.patch(
            f"/api/v1/products/{product['id']}",
            headers=self.ah,
            json={"tolerance": "As specified"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["tolerance"], "As specified")
        warehouse = self.c.get("/api/v1/warehouses", headers=self.ah).json()[0]
        batch = self.c.post(
            "/api/v1/inventory/batches",
            headers=self.ah,
            json={
                "batch_number": "TEST-BATCH-JOURNEY",
                "product_id": product["id"],
                "warehouse_id": warehouse["id"],
                "received_quantity": 25,
                "unit": "MT",
            },
        ).json()
        self.assertEqual(batch["available_quantity"], "25.000")

        # Customer browses catalogue and submits RFQ (identity enforced by profile)
        self.assertTrue(any(p["id"] == product["id"] for p in self.c.get("/api/v1/products", headers=self.ch).json()))
        rfq = self.c.post(
            "/api/v1/quotations",
            headers=self.ch,
            json={
                "buyer_name": "Spoofed Name",
                "buyer_email": "spoof@example.com",
                "items": [{"product_id": product["id"], "quantity": 6}],
            },
        ).json()
        self.assertEqual(rfq["buyer_email"], "buyer@acme.com")
        self.assertEqual(rfq["customer_profile_id"], 1)
        self.assertEqual(rfq["items"][0]["shape"], "Round Bars")
        self.assertEqual(rfq["items"][0]["finish"], "Bright (Cold Drawn)")
        self.assertEqual(rfq["items"][0]["dimensions"], "16 mm")

        # Admin issues quotation
        quoted = self.c.post(
            f"/api/v1/quotations/{rfq['id']}/quote",
            headers=self.ah,
            json={
                "valid_until": "2030-01-01T00:00:00",
                "admin_notes": "Ex-works Chennai",
                "items": [{"item_id": rfq["items"][0]["id"], "unit_price": 51000}],
            },
        ).json()
        self.assertEqual(quoted["status"], "QUOTED")
        self.assertEqual(quoted["subtotal_amount"], "306000.00")

        # Customer accepts -> order + automatic certificate
        accepted = self.c.post(f"/api/v1/quotations/{rfq['id']}/accept", headers=self.ch).json()
        order = accepted["order"]
        self.assertEqual(order["status"], "RESERVED")
        self.assertEqual(sum(len(i["allocations"]) for i in order["items"]), 1)
        self.assertEqual(order["items"][0]["finish"], "Bright (Cold Drawn)")

        certs = self.c.get("/api/v1/certificates", headers=self.ch).json()
        cert = next(c for c in certs if c["order_id"] == order["id"])
        self.assertIn("TEST-BATCH-JOURNEY", cert["batch_numbers"])
        self.assertEqual(cert["shape_summary"], "Round Bars")
        self.assertEqual(cert["finish_summary"], "Bright (Cold Drawn)")
        self.assertEqual(cert["dimensions_summary"], "16 mm")

        # Customer downloads PDF
        pdf = self.c.get(f"/api/v1/certificates/{cert['id']}/download", headers=self.ch)
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf.content[:4], b"%PDF")

        # Public verification exposes only approved purchase/batch info
        public = self.c.get(f"/api/v1/certificates/public/{cert['certificate_number']}").json()
        self.assertEqual(public["status"], "VALID")
        self.assertEqual(public["order_number"], order["order_number"])
        self.assertEqual(public["shape_summary"], "Round Bars")
        self.assertEqual(public["finish_summary"], "Bright (Cold Drawn)")
        self.assertEqual(public["dimensions_summary"], "16 mm")
        self.assertNotIn("buyer_email", public)
        self.assertNotIn("buyer_phone", public)
        self.assertNotIn("address", public)
        self.assertIn("no blockchain", public["verification_method"].lower())
        self.assertEqual(len(public["batches"]), 1)
        self.assertEqual(public["batches"][0]["batch_number"], "TEST-BATCH-JOURNEY")
        trace_code = public["batches"][0]["traceability_code"]
        self.assertEqual(self.c.get(f"/api/v1/trace/{trace_code}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/v1/inventory/batches/{batch['id']}/qr").content[:4], b"\x89PNG")

    def test_03_customer_isolation(self) -> None:
        certs = self.c.get("/api/v1/certificates", headers=self.ch).json()
        cert = certs[0]
        quote = self.c.get("/api/v1/quotations", headers=self.ch).json()[-1]
        reg = self.c.post(
            "/api/v1/auth/register",
            json={"full_name": "Rival Buyer", "email": "rival@buyer.com", "password": "Secret123"},
        ).json()
        rh = {"Authorization": f"Bearer {reg['access_token']}"}
        self.assertEqual(self.c.get("/api/v1/quotations", headers=rh).json(), [])
        self.assertEqual(self.c.get("/api/v1/orders", headers=rh).json(), [])
        self.assertEqual(self.c.get("/api/v1/certificates", headers=rh).json(), [])
        self.assertEqual(self.c.get(f"/api/v1/quotations/{quote['id']}", headers=rh).status_code, 404)
        self.assertEqual(self.c.post(f"/api/v1/quotations/{quote['id']}/accept", headers=rh).status_code, 404)
        self.assertEqual(self.c.get(f"/api/v1/certificates/{cert['id']}/download", headers=rh).status_code, 404)

    def test_04_admin_sees_all_and_mtc_access(self) -> None:
        batch = self.c.get("/api/v1/inventory/batches", headers=self.ah).json()[-1]
        upload = self.c.post(
            f"/api/v1/inventory/batches/{batch['id']}/documents",
            headers=self.ah,
            files={"file": ("mtc.pdf", b"%PDF-1.4 test", "application/pdf")},
            data={"notes": "Mill certificate"},
        )
        self.assertEqual(upload.status_code, 200)
        doc_id = upload.json()["id"]
        self.assertEqual(self.c.get(f"/api/v1/inventory/batches/{batch['id']}/documents/{doc_id}", headers=self.ah).status_code, 200)
        self.assertEqual(self.c.get(f"/api/v1/inventory/batches/{batch['id']}/documents/{doc_id}", headers=self.ch).status_code, 403)
        self.assertGreaterEqual(len(self.c.get("/api/v1/quotations", headers=self.ah).json()), 12)
        self.assertGreaterEqual(len(self.c.get("/api/v1/orders", headers=self.ah).json()), 3)
        self.assertEqual(self.c.get("/api/v1/customers", headers=self.ah).status_code, 200)


if __name__ == "__main__":
    unittest.main()
