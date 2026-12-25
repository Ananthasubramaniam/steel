"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, QrCode, Upload, Layers, Search, ExternalLink, Download } from "lucide-react";
import { API_BASE_URL, apiDownload, apiGet, apiPost, apiUpload } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatQty, Modal, PageHeader, Surface, statusVariant } from "@/components/ui/kit";
import type { InventoryBatch, Product, Warehouse, BatchDocument, CreateBatchPayload } from "@/types/inventory";

export default function AdminBatchesPage() {
  const [batches, setBatches] = useState<InventoryBatch[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<InventoryBatch | null>(null);
  const [docs, setDocs] = useState<BatchDocument[]>([]);
  const [form, setForm] = useState({ batch_number: "", product_id: "", warehouse_id: "", received_quantity: "", unit: "MT", notes: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [b, p, w] = await Promise.all([
        apiGet<InventoryBatch[]>("/api/v1/inventory/batches"),
        apiGet<Product[]>("/api/v1/products"),
        apiGet<Warehouse[]>("/api/v1/warehouses"),
      ]);
      setBatches(b); setProducts(p); setWarehouses(w);
    } catch (e) { setError(e instanceof Error ? e.message : "Failed to load batches."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => batches.filter((b) => {
    const q = search.toLowerCase();
    return !q || `${b.batch_number} ${b.product.name} ${b.product.grade} ${b.warehouse.name} ${b.traceability_code ?? ""}`.toLowerCase().includes(q);
  }), [batches, search]);

  const openCreate = () => {
    setForm({ batch_number: "", product_id: products[0] ? String(products[0].id) : "", warehouse_id: warehouses[0] ? String(warehouses[0].id) : "", received_quantity: "", unit: products[0]?.unit || "MT", notes: "" });
    setFormError(null); setOpen(true);
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setFormError(null); setBusy(true);
    try {
      const payload: CreateBatchPayload = {
        batch_number: form.batch_number.trim(),
        product_id: Number(form.product_id),
        warehouse_id: Number(form.warehouse_id),
        received_quantity: Number(form.received_quantity),
        unit: form.unit.trim() || "MT",
        notes: form.notes.trim() || undefined,
      };
      await apiPost<InventoryBatch>("/api/v1/inventory/batches", payload);
      setOpen(false); await load();
    } catch (err) { setFormError(err instanceof Error ? err.message : "Failed to create batch."); }
    finally { setBusy(false); }
  };

  const openDetails = async (b: InventoryBatch) => {
    setSelected(b); setDocs([]);
    try {
      const detail = await apiGet<InventoryBatch & { documents?: BatchDocument[] }>(`/api/v1/inventory/batches/${b.id}`);
      setDocs(detail.documents ?? []);
    } catch { /* detail optional */ }
  };

  const uploadDoc = async (file: File) => {
    if (!selected) return;
    setFormError(null); setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      await apiUpload(`/api/v1/inventory/batches/${selected.id}/documents`, fd);
      await openDetails(selected);
    } catch (err) { setFormError(err instanceof Error ? err.message : "Upload failed."); }
    finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title="Batch management" description="Register incoming steel batches with traceability codes and Mill Test Certificates."
        actions={<button onClick={openCreate} className="btn-primary"><Plus className="h-4 w-4" /> Add batch</button>} />
      {error && <Alert>{error}</Alert>}
      <Surface>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div><h2 className="text-sm font-semibold text-[#0b1f33]">Inventory batches</h2><p className="mt-0.5 text-xs text-slate-500">{batches.length} batches recorded</p></div>
          <div className="relative w-full sm:w-72"><Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" /><input className="field h-9 pl-9" placeholder="Search batch, product, code…" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
        </div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading batches…</div> : filtered.length === 0 ? (
          <EmptyState icon={<Layers className="h-8 w-8" />} title="No batches found" description="Add a batch to make stock available for buyer RFQs." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Batch</th><th className="th">Product</th><th className="th">Warehouse</th><th className="th text-right">Received</th><th className="th text-right">Available</th><th className="th text-right">Reserved</th><th className="th">Status</th><th className="th">Traceability</th></tr></thead>
              <tbody>
                {filtered.map((b) => (
                  <tr key={b.id} className="table-row">
                    <td className="td"><button onClick={() => openDetails(b)} className="font-medium text-[#2f6f91] hover:underline">{b.batch_number}</button><p className="text-xs text-slate-400">{formatDate(b.received_at)}</p></td>
                    <td className="td"><p className="font-medium text-slate-900">{b.product.name}</p><p className="text-xs text-slate-500">{b.product.grade}{b.product.finish ? ` · ${b.product.finish}` : ""}{b.product.dimensions || b.product.diameter ? ` · ${b.product.dimensions || b.product.diameter}` : ""}</p></td>
                    <td className="td text-slate-600">{b.warehouse.name}</td>
                    <td className="td text-right">{formatQty(b.received_quantity)} {b.unit}</td>
                    <td className="td text-right font-semibold text-slate-900">{formatQty(b.available_quantity)} {b.unit}</td>
                    <td className="td text-right">{formatQty(b.reserved_quantity)} {b.unit}</td>
                    <td className="td"><Badge variant={statusVariant(b.status)}>{b.status}</Badge></td>
                    <td className="td"><button onClick={() => openDetails(b)} className="inline-flex items-center gap-1 text-xs font-medium text-[#2f6f91] hover:underline"><QrCode className="h-3.5 w-3.5" /> View</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Surface>

      <Modal open={open} onClose={() => setOpen(false)} title="Register inventory batch">
        <form onSubmit={create} className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2"><label className="label">Batch number *</label><input className="field" required value={form.batch_number} onChange={(e) => setForm({ ...form, batch_number: e.target.value })} placeholder="e.g. TBI-2026-B101" /></div>
          <div className="sm:col-span-2"><label className="label">Product *</label><select className="field" required value={form.product_id} onChange={(e) => { const p = products.find((x) => String(x.id) === e.target.value); setForm({ ...form, product_id: e.target.value, unit: p?.unit || form.unit }); }}><option value="">Select product</option>{products.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.grade}</option>)}</select></div>
          <div><label className="label">Warehouse *</label><select className="field" required value={form.warehouse_id} onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}><option value="">Select warehouse</option>{warehouses.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}</select></div>
          <div><label className="label">Received quantity *</label><input className="field" type="number" min="0.001" step="0.001" required value={form.received_quantity} onChange={(e) => setForm({ ...form, received_quantity: e.target.value })} /></div>
          <div><label className="label">Unit</label><input className="field" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
          <div className="sm:col-span-2"><label className="label">Notes</label><input className="field" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
          {formError && <div className="sm:col-span-2"><Alert>{formError}</Alert></div>}
          <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button className="btn-primary" disabled={busy}>Register batch</button></div>
        </form>
      </Modal>

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `Batch ${selected.batch_number}` : ""} wide>
        {selected && (
          <div className="space-y-5">
            <div className="grid gap-3 rounded-lg bg-slate-50 p-4 sm:grid-cols-2">
              <div><p className="text-xs text-slate-500">Product</p><p className="text-sm font-medium">{selected.product.name} · {selected.product.grade}{selected.product.finish ? ` · ${selected.product.finish}` : ""}</p></div>
              <div><p className="text-xs text-slate-500">Dimensions</p><p className="text-sm font-medium">{selected.product.dimensions || selected.product.diameter || "—"}{selected.product.length ? ` · ${selected.product.length}` : ""}</p></div>
              <div><p className="text-xs text-slate-500">Warehouse</p><p className="text-sm font-medium">{selected.warehouse.name}</p></div>
              <div><p className="text-xs text-slate-500">Traceability code</p><p className="font-mono text-sm font-medium">{selected.traceability_code}</p></div>
              <div><p className="text-xs text-slate-500">Available / Reserved</p><p className="text-sm font-medium">{formatQty(selected.available_quantity)} / {formatQty(selected.reserved_quantity)} {selected.unit}</p></div>
            </div>
            <div className="flex flex-wrap gap-2">
              <a href={`${API_BASE_URL}/api/v1/inventory/batches/${selected.id}/qr`} target="_blank" rel="noreferrer" className="btn-secondary btn-sm"><QrCode className="h-3.5 w-3.5" /> Batch QR</a>
              {selected.traceability_code && <a href={`/verify?code=${selected.traceability_code}`} target="_blank" className="btn-secondary btn-sm"><ExternalLink className="h-3.5 w-3.5" /> Public verification</a>}
            </div>
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#0b1f33]">Mill Test Certificates / documents</h3>
                <label className="btn-primary btn-sm cursor-pointer"><Upload className="h-3.5 w-3.5" /> {busy ? "Uploading…" : "Upload MTC"}<input type="file" accept=".pdf,image/png,image/jpeg" className="hidden" disabled={busy} onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadDoc(f); e.target.value = ""; }} /></label>
              </div>
              {formError && <div className="mt-2"><Alert>{formError}</Alert></div>}
              {docs.length === 0 ? <p className="mt-3 text-xs text-slate-500">No documents uploaded for this batch.</p> : (
                <div className="mt-3 divide-y divide-slate-100 rounded-lg border border-slate-200">
                  {docs.map((d) => (
                    <div key={d.id} className="flex items-center justify-between px-3 py-2.5 text-sm">
                      <div><p className="font-medium text-slate-900">{d.original_filename}</p><p className="text-xs text-slate-500">{d.document_type} · {formatDate(d.uploaded_at)}</p></div>
                      <button onClick={() => apiDownload(`/api/v1/inventory/batches/${selected.id}/documents/${d.id}`, d.original_filename).catch((err) => setFormError(err instanceof Error ? err.message : "Download failed."))} className="btn-secondary btn-sm"><Download className="h-3.5 w-3.5" /></button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>
    </>
  );
}
