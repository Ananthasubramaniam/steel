import json
import os
import sqlite3
import sys
import tempfile
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = "http://127.0.0.1:8000/api/v1"


def call(method, path, body=None, data=None, headers=None):
    hdrs = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    payload = None
    if body is not None:
        payload = json.dumps(body).encode()
        hdrs["Content-Type"] = "application/json"
    elif data is not None:
        payload = data
    req = urllib.request.Request(BASE + path, data=payload, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            ct = r.headers.get("Content-Type", "")
            return r.status, (json.loads(raw.decode()) if "application/json" in ct else raw), r.headers
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode()), e.headers
        except Exception:
            return e.code, raw.decode(errors="replace"), e.headers

results = []


def ok(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS" if cond else "FAIL") + " - " + name + (f" :: {detail}" if detail else ""))

# 0. baseline
s, prods, _ = call("GET", "/products")
ok("Products endpoint works", s == 200 and isinstance(prods, list) and len(prods) > 0, f"status={s}")
pid = prods[0]["id"]
s, batches, _ = call("GET", "/inventory/batches")
ok("Batches endpoint includes traceability code", s == 200 and batches and batches[0].get("traceability_code"), f"code={batches[0].get('traceability_code') if batches else None}")
code = batches[0]["traceability_code"]

# public verification
s, verify, _ = call("GET", f"/trace/{code}")
ok("Public verification API works", s == 200 and verify["batch_number"] == batches[0]["batch_number"], f"status={s}")
ok("Public verification hides private fields", all(k not in verify for k in ["warehouse", "buyer", "customer", "available_quantity", "reserved_quantity"]))
s, png, hdrs = call("GET", f"/trace/{code}/qr")
ok("QR code PNG generated", s == 200 and png[:8] == b"\x89PNG\r\n\x1a\n" and "image/png" in hdrs.get("Content-Type", ""), f"bytes={len(png) if isinstance(png, bytes) else 0}")

# MTC upload
boundary = "----steel-test-boundary"
file_bytes = b"%PDF-1.4\nTest MTC certificate\n%%EOF\n"
body = (
    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"mtc-test.pdf\"\r\nContent-Type: application/pdf\r\n\r\n"
).encode() + file_bytes + f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"notes\"\r\n\r\nHeat test cert\r\n--{boundary}--\r\n".encode()
s, doc, _ = call("POST", f"/inventory/batches/{batches[0]['id']}/documents", data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
ok("MTC upload stores metadata", s == 200 and doc.get("id") and doc.get("original_filename") == "mtc-test.pdf", f"status={s}")
s, downloaded, hdrs = call("GET", f"/inventory/batches/{batches[0]['id']}/documents/{doc['id']}")
ok("MTC document download works", s == 200 and downloaded == file_bytes, f"status={s}")
s, verify2, _ = call("GET", f"/trace/{code}")
ok("Verification shows associated certificate", s == 200 and any(d["id"] == doc["id"] for d in verify2.get("documents", [])))

# ensure enough stock for a fresh acceptance test
s, batches2, _ = call("GET", "/inventory/batches")
batch_id = batches2[0]["id"]
# check current availability; receive more if needed
if float(batches2[0]["available_quantity"]) < 5:
    s, mv, _ = call("POST", "/inventory/movements", {"batch_id": batch_id, "movement_type": "RECEIPT", "quantity": 10, "reference": "TEST-RESTOCK"})
    ok("Restock for acceptance test", s == 201, f"status={s}")
    s, batches2, _ = call("GET", "/inventory/batches")

avail_before = float(batches2[0]["available_quantity"])
# create+quote+accept RFQ
valid_until = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
s, q, _ = call("POST", "/quotations", {"buyer_name": "Alloc Buyer", "buyer_company": "AB", "buyer_email": "alloc@buyer.example", "items": [{"product_id": pid, "quantity": 3}]})
ok("Create RFQ", s == 201 and q.get("status") == "REQUESTED", f"q={q.get('quote_number')}")
qid = q["id"]; iid = q["items"][0]["id"]
s, quoted, _ = call("POST", f"/quotations/{qid}/quote", {"valid_until": valid_until, "items": [{"item_id": iid, "unit_price": 100}]})
ok("Quote RFQ", s == 200 and quoted.get("status") == "QUOTED")
s, accepted, _ = call("POST", f"/quotations/{qid}/accept")
ok("Accept creates order", s == 200 and accepted["order"]["status"] == "RESERVED", f"order={accepted['order']['order_number']}")
order = accepted["order"]
allocs = [a for item in order["items"] for a in item["allocations"]]
ok("Order item linked to batch allocation", len(allocs) >= 1 and allocs[0]["status"] == "RESERVED" and float(allocs[0]["quantity"]) == 3.0, f"allocs={allocs}")
s, movs, _ = call("GET", f"/inventory/movements?batch_id={batch_id}")
reserve_movs = [m for m in movs if m["movement_type"] == "RESERVE" and m["reference"] == order["order_number"]]
ok("RESERVE movement recorded with order reference", len(reserve_movs) >= 1 and float(reserve_movs[0]["quantity"]) == 3.0, f"count={len(reserve_movs)}")

s, batches_after, _ = call("GET", "/inventory/batches")
ok("Available stock reduced by reservation", abs(float(batches_after[0]["available_quantity"]) - (avail_before - 3)) < 0.001, f"before={avail_before} after={batches_after[0]['available_quantity']}")
ok("Reserved stock increased by reservation", abs(float(batches_after[0]["reserved_quantity"]) - 3) < 0.001, f"reserved={batches_after[0]['reserved_quantity']}")

# double reservation: create another quote within remaining stock; drain unavailable by reserving too much -> blocked
s, q2, _ = call("POST", "/quotations", {"buyer_name": "Reserve Race", "buyer_email": "race@buyer.example", "items": [{"product_id": pid, "quantity": 2}]})
if s == 201:
    s, q2q, _ = call("POST", f"/quotations/{q2['id']}/quote", {"valid_until": valid_until, "items": [{"item_id": q2["items"][0]["id"], "unit_price": 100}]})
    s, a2, _ = call("POST", f"/quotations/{q2['id']}/accept")
    ok("Second order can reserve remaining stock", s == 200)
    s, b2, _ = call("GET", "/inventory/batches")
    # now attempt one more order bigger than remaining available -> blocked
    remaining = float(b2[0]["available_quantity"])
    if remaining > 0:
        s, q3, _ = call("POST", "/quotations", {"buyer_name": "Over", "buyer_email": "over@buyer.example", "items": [{"product_id": pid, "quantity": round(remaining + 1, 3)}]})
        ok("RFQ over remaining available stock blocked", s == 409, f"status={s}")
else:
    ok("Second order can reserve remaining stock", False, f"create failed status={s}")

# cancellation releases reservation
s, cancelled, _ = call("POST", f"/orders/{order['id']}/cancel")
ok("Cancel order releases reservation", s == 200 and cancelled["status"] == "CANCELLED")
s, movs2, _ = call("GET", f"/inventory/movements?batch_id={batch_id}")
rel = [m for m in movs2 if m["movement_type"] == "RELEASE" and m["reference"] == order["order_number"]]
ok("RELEASE movement recorded", len(rel) >= 1)
s, b3, _ = call("GET", "/inventory/batches")
alloc_state = [a for item in cancelled["items"] for a in item["allocations"]]
ok("Allocation marked RELEASED", alloc_state and alloc_state[0]["status"] == "RELEASED")

# dispatch path: reserve a new small order then dispatch
s, q4, _ = call("POST", "/quotations", {"buyer_name": "Dispatch Buyer", "buyer_email": "disp@buyer.example", "items": [{"product_id": pid, "quantity": 1}]})
if s == 201:
    s, _, _ = call("POST", f"/quotations/{q4['id']}/quote", {"valid_until": valid_until, "items": [{"item_id": q4["items"][0]["id"], "unit_price": 100}]})
    s, a4, _ = call("POST", f"/quotations/{q4['id']}/accept")
    oid = a4["order"]["id"]
    s, disp, _ = call("POST", f"/orders/{oid}/dispatch")
    ok("Dispatch converts reserved to issued", s == 200 and disp["status"] == "DISPATCHED")
    dm = [a for item in disp["items"] for a in item["allocations"]]
    ok("Allocation marked ISSUED", dm and dm[0]["status"] == "ISSUED")
else:
    ok("Dispatch path create order", False, f"status={s}")

# DB sanity: no negative inventory, one order per quote, allocations exist
conn = sqlite3.connect("steel.db")
neg = conn.execute("SELECT COUNT(*) FROM inventory_batches WHERE available_quantity < 0 OR reserved_quantity < 0").fetchone()[0]
alloc_count = conn.execute("SELECT COUNT(*) FROM order_batch_allocations").fetchone()[0]
ok("No negative inventory balances", neg == 0, f"negative={neg}")
ok("Allocation rows persisted", alloc_count >= 2, f"allocations={alloc_count}")
conn.close()

passed = sum(1 for _, c, _ in results if c)
print(f"\nTOTAL: {passed}/{len(results)} passed")
sys.exit(0 if passed == len(results) else 1)
