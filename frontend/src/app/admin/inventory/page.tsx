"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, RefreshCw, Warehouse as WarehouseIcon, ArrowLeftRight } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDateTime, formatQty, Modal, PageHeader, StatCard, Surface } from "@/components/ui/kit";
import type { InventoryBatch, StockMovement, Warehouse } from "@/types/inventory";

export default function AdminInventoryPage() {
  const [batches, setBatches] = useState<InventoryBatch[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [whOpen, setWhOpen] = useState(false);
  const [whForm, setWhForm] = useState({ name: "", location: "" });
  const [mvOpen, setMvOpen] = useState(false);
  const [mvForm, setMvForm] = useState({ batch_id: "", movement_type: "ADJUSTMENT_IN", quantity: "", reference: "", notes: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [b, w, m] = await Promise.all([
        apiGet<InventoryBatch[]>("/api/v1/inventory/batches"),
        apiGet<Warehouse[]>("/api/v1/warehouses"),
        apiGet<StockMovement[]>("/api/v1/inventory/movements"),
      ]);
      setBatches(b); setWarehouses(w); setMovements(m);
    } catch (e) { setError(e instanceof Error ? e.message : "Failed to load inventory."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const byWarehouse = useMemo(() => warehouses.map((w) => {
    const wb = batches.filter((b) => b.warehouse_id === w.id);
    return {
      ...w,
      batchCount: wb.length,
      available: summarizeQuantities(wb, (batch) => Number(batch.available_quantity || 0)),
      reserved: summarizeQuantities(wb, (batch) => Number(batch.reserved_quantity || 0)),
    };
  }), [warehouses, batches]);

  const totalAvailable = summarizeQuantities(batches, (batch) => Number(batch.available_quantity || 0));
  const totalReserved = summarizeQuantities(batches, (batch) => Number(batch.reserved_quantity || 0));

  const createWarehouse = async (e: React.FormEvent) => {
    e.preventDefault(); setFormError(null); setBusy(true);
    try {
      await apiPost("/api/v1/warehouses", whForm);
      setWhOpen(false); setWhForm({ name: "", location: "" }); await load();
    } catch (err) { setFormError(err instanceof Error ? err.message : "Failed to add warehouse."); }
    finally { setBusy(false); }
  };

  const recordMovement = async (e: React.FormEvent) => {
    e.preventDefault(); setFormError(null); setBusy(true);
    try {
      await apiPost("/api/v1/inventory/movements", {
        batch_id: Number(mvForm.batch_id),
        movement_type: mvForm.movement_type,
        quantity: Number(mvForm.quantity),
        reference: mvForm.reference.trim() || null,
        notes: mvForm.notes.trim() || null,
      });
      setMvOpen(false); setMvForm({ batch_id: "", movement_type: "ADJUSTMENT_IN", quantity: "", reference: "", notes: "" }); await load();
    } catch (err) { setFormError(err instanceof Error ? err.message : "Failed to record movement."); }
    finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title="Inventory" description="Warehouse-level stock overview and auditable stock movements."
        actions={
          <>
            <button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>
            <button onClick={() => { setFormError(null); setWhOpen(true); }} className="btn-secondary"><Plus className="h-4 w-4" /> Warehouse</button>
            <button onClick={() => { setFormError(null); setMvForm((f) => ({ ...f, batch_id: batches[0] ? String(batches[0].id) : "" })); setMvOpen(true); }} className="btn-primary"><ArrowLeftRight className="h-4 w-4" /> Stock movement</button>
          </>
        } />
      {error && <Alert>{error}</Alert>}
      {loading ? <Surface className="p-10 text-center text-sm text-slate-500">Loading inventory…</Surface> : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Available stock" value={totalAvailable} detail="Across open batches" icon={<WarehouseIcon className="h-4 w-4" />} />
            <StatCard label="Reserved stock" value={totalReserved} detail="Allocated to confirmed orders" />
            <StatCard label="Warehouses" value={warehouses.length} detail="Active storage locations" />
          </div>

          <Surface>
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-sm font-semibold text-[#0b1f33]">Stock by product and batch</h2>
              <p className="mt-0.5 text-xs text-slate-500">Available and reserved quantities from the live batch ledger.</p>
            </div>
            {batches.length === 0 ? <EmptyState title="No inventory batches" description="Register a batch to make stock available for quotations." /> : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="border-b border-slate-100 bg-slate-50/70">
                    <tr><th className="th">Product</th><th className="th">Grade / finish</th><th className="th">Dimensions</th><th className="th">Batch reference</th><th className="th text-right">Available</th><th className="th text-right">Reserved</th></tr>
                  </thead>
                  <tbody>
                    {batches.map((batch) => (
                      <tr key={batch.id} className="table-row">
                        <td className="td font-medium text-slate-900">{batch.product.name}<p className="text-xs text-slate-500">{batch.product.shape || batch.product.category}</p></td>
                        <td className="td">{batch.product.grade}<p className="text-xs text-slate-500">{batch.product.finish || "Finish not specified"}</p></td>
                        <td className="td text-slate-600">{batch.product.dimensions || batch.product.diameter || "—"}{batch.product.length ? ` · ${batch.product.length}` : ""}</td>
                        <td className="td font-mono text-xs text-slate-700">{batch.batch_number}</td>
                        <td className="td text-right font-semibold text-slate-900">{formatQty(batch.available_quantity)} {batch.unit}</td>
                        <td className="td text-right text-slate-700">{formatQty(batch.reserved_quantity)} {batch.unit}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Surface>

          <Surface>
            <div className="border-b border-slate-100 px-5 py-4"><h2 className="text-sm font-semibold text-[#0b1f33]">Warehouse stock</h2></div>
            {byWarehouse.length === 0 ? <EmptyState title="No warehouses configured" /> : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Warehouse</th><th className="th">Location</th><th className="th text-right">Batches</th><th className="th text-right">Available</th><th className="th text-right">Reserved</th></tr></thead>
                  <tbody>
                    {byWarehouse.map((w) => (
                      <tr key={w.id} className="table-row">
                        <td className="td font-medium text-slate-900">{w.name}</td>
                        <td className="td text-slate-600">{w.location}</td>
                        <td className="td text-right">{w.batchCount}</td>
                        <td className="td text-right font-medium">{w.available}</td>
                        <td className="td text-right">{w.reserved}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Surface>

          <Surface>
            <div className="border-b border-slate-100 px-5 py-4">
              <h2 className="text-sm font-semibold text-[#0b1f33]">Recent stock movements</h2>
              <p className="mt-0.5 text-xs text-slate-500">Every receipt, reservation, release and dispatch is recorded for auditability.</p>
            </div>
            {movements.length === 0 ? <EmptyState title="No stock movements yet" /> : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Date</th><th className="th">Batch</th><th className="th">Type</th><th className="th text-right">Quantity</th><th className="th">Reference</th><th className="th">Notes</th></tr></thead>
                  <tbody>
                    {movements.slice(0, 20).map((m) => (
                      <tr key={m.id} className="table-row">
                        <td className="td whitespace-nowrap text-slate-500">{formatDateTime(m.created_at)}</td>
                        <td className="td font-medium text-slate-900">{m.batch_number ?? `#${m.batch_id}`}</td>
                        <td className="td"><Badge variant={m.movement_type === "RECEIPT" ? "success" : m.movement_type === "RESERVE" ? "info" : "neutral"}>{m.movement_type.replace("_", " ")}</Badge></td>
                        <td className="td text-right">{formatQty(m.quantity)}</td>
                        <td className="td text-slate-600">{m.reference || "—"}</td>
                        <td className="td text-xs text-slate-500">{m.notes || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Surface>
        </div>
      )}

      <Modal open={whOpen} onClose={() => setWhOpen(false)} title="Add warehouse">
        <form onSubmit={createWarehouse} className="space-y-4">
          <div><label className="label">Warehouse name *</label><input className="field" required value={whForm.name} onChange={(e) => setWhForm({ ...whForm, name: e.target.value })} /></div>
          <div><label className="label">Location *</label><input className="field" required value={whForm.location} onChange={(e) => setWhForm({ ...whForm, location: e.target.value })} placeholder="e.g. Chennai, Tamil Nadu" /></div>
          {formError && <Alert>{formError}</Alert>}
          <div className="flex justify-end gap-2"><button type="button" onClick={() => setWhOpen(false)} className="btn-secondary">Cancel</button><button className="btn-primary" disabled={busy}>Create warehouse</button></div>
        </form>
      </Modal>

      <Modal open={mvOpen} onClose={() => setMvOpen(false)} title="Record stock movement">
        <form onSubmit={recordMovement} className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2"><label className="label">Inventory batch *</label><select className="field" required value={mvForm.batch_id} onChange={(e) => setMvForm({ ...mvForm, batch_id: e.target.value })}>{batches.map((b) => <option key={b.id} value={b.id}>{b.batch_number} · {b.product.name} (Avail {formatQty(b.available_quantity)} {b.unit})</option>)}</select></div>
          <div><label className="label">Movement type *</label><select className="field" value={mvForm.movement_type} onChange={(e) => setMvForm({ ...mvForm, movement_type: e.target.value })}>
            <option value="ADJUSTMENT_IN">Adjustment In</option><option value="ADJUSTMENT_OUT">Adjustment Out</option><option value="RECEIPT">Receipt</option><option value="ISSUE">Issue</option><option value="RELEASE">Release</option>
          </select></div>
          <div><label className="label">Quantity *</label><input className="field" type="number" min="0.001" step="0.001" required value={mvForm.quantity} onChange={(e) => setMvForm({ ...mvForm, quantity: e.target.value })} /></div>
          <div><label className="label">Reference</label><input className="field" value={mvForm.reference} onChange={(e) => setMvForm({ ...mvForm, reference: e.target.value })} /></div>
          <div><label className="label">Notes</label><input className="field" value={mvForm.notes} onChange={(e) => setMvForm({ ...mvForm, notes: e.target.value })} /></div>
          {formError && <div className="sm:col-span-2"><Alert>{formError}</Alert></div>}
          <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" onClick={() => setMvOpen(false)} className="btn-secondary">Cancel</button><button className="btn-primary" disabled={busy}>Record movement</button></div>
        </form>
      </Modal>
    </>
  );
}

function summarizeQuantities(batches: InventoryBatch[], quantityOf: (batch: InventoryBatch) => number) {
  const totals = new Map<string, number>();
  for (const batch of batches) totals.set(batch.unit, (totals.get(batch.unit) ?? 0) + quantityOf(batch));
  return Array.from(totals, ([unit, quantity]) => `${formatQty(quantity)} ${unit}`).join(" · ") || "0 MT";
}
