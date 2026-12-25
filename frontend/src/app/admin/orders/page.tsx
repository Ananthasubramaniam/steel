"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Truck, XCircle, ShoppingCart } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDateTime, formatMoney, formatQty, PageHeader, Surface, statusVariant } from "@/components/ui/kit";
import type { Order } from "@/types/quotation";
import type { Certificate } from "@/types/inventory";

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [certificates, setCertificates] = useState<Certificate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [o, c] = await Promise.all([
        apiGet<Order[]>("/api/v1/orders"),
        apiGet<Certificate[]>("/api/v1/certificates"),
      ]);
      setOrders(o); setCertificates(c);
    } catch (e) { setError(e instanceof Error ? e.message : "Failed to load orders."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const certByOrder = useMemo(() => new Map(certificates.map((c) => [c.order_id, c])), [certificates]);

  const act = async (order: Order, action: "dispatch" | "cancel") => {
    setError(null); setSuccess(null); setBusyId(order.id);
    try {
      const updated = await apiPost<Order>(`/api/v1/orders/${order.id}/${action}`, {});
      setSuccess(`${updated.order_number} marked ${updated.status}.`);
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : `Failed to ${action} order.`); }
    finally { setBusyId(null); }
  };

  return (
    <>
      <PageHeader title="Orders" description="Confirmed sales orders, batch allocations, fulfilment and certificates."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}
      {success && <Alert tone="success">{success}</Alert>}
      {loading ? <Surface className="p-10 text-center text-sm text-slate-500">Loading orders…</Surface> : orders.length === 0 ? (
        <Surface><EmptyState icon={<ShoppingCart className="h-8 w-8" />} title="No orders yet" description="Orders are created when a buyer accepts an issued quotation." /></Surface>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const cert = certByOrder.get(order.id);
            return (
              <Surface key={order.id} className="overflow-hidden">
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-[#0b1f33]">{order.order_number}</h2>
                      <Badge variant={statusVariant(order.status)}>{order.status}</Badge>
                      {cert && <Badge variant="success">CERTIFICATE ISSUED</Badge>}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">Created {formatDateTime(order.created_at)}{order.notes ? ` · ${order.notes}` : ""}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {cert && <span className="rounded-md bg-slate-100 px-2.5 py-1 font-mono text-xs text-slate-700">{cert.certificate_number}</span>}
                    {order.status !== "CANCELLED" && order.status !== "DISPATCHED" && (
                      <>
                        <button onClick={() => act(order, "cancel")} disabled={busyId === order.id} className="btn-danger btn-sm"><XCircle className="h-3.5 w-3.5" /> Cancel</button>
                        <button onClick={() => act(order, "dispatch")} disabled={busyId === order.id} className="btn-primary btn-sm"><Truck className="h-3.5 w-3.5" /> Mark dispatched</button>
                      </>
                    )}
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Product</th><th className="th">Grade</th><th className="th text-right">Quantity</th><th className="th text-right">Unit price</th><th className="th text-right">Line total</th><th className="th">Batch allocations</th></tr></thead>
                    <tbody>
                      {order.items.map((it) => (
                        <tr key={it.id} className="table-row">
                          <td className="td font-medium text-slate-900">{it.product_name}</td>
                          <td className="td">{it.grade}<p className="text-xs text-slate-500">{[it.shape, it.finish, it.dimensions].filter(Boolean).join(" · ") || "—"}</p></td>
                          <td className="td text-right">{formatQty(it.quantity)} {it.unit}</td>
                          <td className="td text-right">{formatMoney(it.unit_price, order.currency)}</td>
                          <td className="td text-right font-medium">{formatMoney(it.line_total, order.currency)}</td>
                          <td className="td">
                            {it.allocations.length === 0 ? <span className="text-xs text-slate-400">—</span> : (
                              <div className="flex flex-wrap gap-1">
                                {it.allocations.map((a) => (
                                  <span key={a.id} className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-700">
                                    {a.batch_number ?? `Batch #${a.batch_id}`} · {formatQty(a.quantity)} ({a.status})
                                  </span>
                                ))}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="flex items-center justify-between border-t border-slate-100 bg-slate-50/40 px-5 py-3">
                  <span className="text-xs text-slate-500">Certificate of Purchase generated automatically on order confirmation</span>
                  <span className="text-sm font-semibold text-[#0b1f33]">Total: {formatMoney(order.total_amount, order.currency)}</span>
                </div>
              </Surface>
            );
          })}
        </div>
      )}
    </>
  );
}
