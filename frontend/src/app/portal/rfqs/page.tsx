"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ClipboardList, CheckCircle2, XCircle, AlertCircle, RefreshCw } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDateTime, formatMoney, formatQty, PageHeader, Surface, statusVariant } from "@/components/ui/kit";
import type { Quotation } from "@/types/quotation";

const FILTERS = ["ALL", "REQUESTED", "QUOTED", "ACCEPTED", "REJECTED", "EXPIRED"] as const;

export default function CustomerRfqsPage() {
  const [quotes, setQuotes] = useState<Quotation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("ALL");
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const q = await apiGet<Quotation[]>("/api/v1/quotations");
      setQuotes(q);
      const created = new URLSearchParams(window.location.search).get("created");
      if (created && q.some((x) => x.quote_number === created)) {
        setSuccess(`RFQ ${created} submitted successfully. TBI will send you a quotation shortly.`);
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Failed to load quotations."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => filter === "ALL" ? quotes : quotes.filter((q) => q.status === filter), [quotes, filter]);

  const decide = async (q: Quotation, action: "accept" | "reject") => {
    setError(null); setSuccess(null); setBusyId(q.id);
    try {
      if (action === "accept") {
        const res = await apiPost<{ order: { order_number: string } }>(`/api/v1/quotations/${q.id}/accept`, {});
        setSuccess(`Quotation ${q.quote_number} accepted. Order ${res.order.order_number} confirmed and your Certificate of Purchase has been generated.`);
      } else {
        await apiPost(`/api/v1/quotations/${q.id}/reject`, {});
        setSuccess(`Quotation ${q.quote_number} rejected.`);
      }
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : `Failed to ${action} quotation.`); }
    finally { setBusyId(null); }
  };

  return (
    <>
      <PageHeader title="My RFQs & quotations" description="Track your submitted requests, review TBI pricing, and accept or reject quotations."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}
      {success && <Alert tone="success"><CheckCircle2 className="mr-2 inline h-4 w-4" />{success}</Alert>}

      <div className="mb-5 flex flex-wrap gap-1.5">
        {FILTERS.map((f) => (
          <button key={f} onClick={() => setFilter(f)} className={`rounded-md px-3 py-1.5 text-xs font-semibold ${filter === f ? "bg-[#102a43] text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"}`}>
            {f === "ALL" ? `All (${quotes.length})` : f}
          </button>
        ))}
      </div>

      {loading ? <Surface className="p-10 text-center text-sm text-slate-500">Loading your quotations…</Surface> : filtered.length === 0 ? (
        <Surface><EmptyState icon={<ClipboardList className="h-8 w-8" />} title="No quotations here" description="Submit an RFQ from the steel catalogue to get started." /></Surface>
      ) : (
        <div className="space-y-4">
          {filtered.map((q) => (
            <Surface key={q.id} className="overflow-hidden">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-5 py-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-semibold text-[#0b1f33]">{q.quote_number}</h2>
                    <Badge variant={statusVariant(q.status)}>{q.status}</Badge>
                    {q.order && <Badge variant="info">ORDER {q.order.order_number}</Badge>}
                  </div>
                  <p className="mt-1 text-xs text-slate-500">Submitted {formatDateTime(q.created_at)}{q.valid_until ? ` · Quote valid until ${formatDateTime(q.valid_until)}` : ""}</p>
                </div>
                <div className="text-right">
                  <p className="text-[11px] uppercase tracking-wide text-slate-500">{q.status === "REQUESTED" ? "Awaiting TBI pricing" : "Quoted total"}</p>
                  <p className="text-base font-semibold text-[#0b1f33]">{formatMoney(q.subtotal_amount, q.currency)}</p>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Product</th><th className="th">Grade / Spec</th><th className="th text-right">Requested</th><th className="th text-right">Unit price</th><th className="th text-right">Line total</th></tr></thead>
                  <tbody>{q.items.map((it) => (
                    <tr key={it.id} className="table-row">
                      <td className="td font-medium text-slate-900">{it.product_name}</td>
                      <td className="td text-slate-600">{it.grade}{[it.shape, it.finish, it.dimensions].filter(Boolean).length ? ` · ${[it.shape, it.finish, it.dimensions].filter(Boolean).join(" · ")}` : ` · ${[it.diameter, it.length].filter(Boolean).join(" × ") || "Standard"}`}</td>
                      <td className="td text-right">{formatQty(it.requested_quantity)} {it.unit}</td>
                      <td className="td text-right">{formatMoney(it.unit_price, q.currency)}</td>
                      <td className="td text-right font-medium">{formatMoney(it.line_total, q.currency)}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/40 px-5 py-3">
                <div className="text-xs text-slate-600">
                  {q.notes && <p>Your note: {q.notes}</p>}
                  {q.admin_notes && <p>TBI note: {q.admin_notes}</p>}
                  {!q.notes && !q.admin_notes && <p>{q.status === "REQUESTED" ? "Awaiting quotation pricing from TBI." : q.status === "ACCEPTED" ? "Accepted — order and certificate are ready." : `Status: ${q.status}`}</p>}
                </div>
                {q.status === "QUOTED" && (
                  <div className="flex gap-2">
                    <button onClick={() => decide(q, "reject")} disabled={busyId === q.id} className="btn-danger btn-sm"><XCircle className="h-3.5 w-3.5" /> Reject</button>
                    <button onClick={() => decide(q, "accept")} disabled={busyId === q.id} className="btn-primary btn-sm"><CheckCircle2 className="h-3.5 w-3.5" /> Accept & confirm order</button>
                  </div>
                )}
                {q.status === "ACCEPTED" && <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700"><AlertCircle className="h-3.5 w-3.5" /> Certificate issued automatically</span>}
              </div>
            </Surface>
          ))}
        </div>
      )}
    </>
  );
}
