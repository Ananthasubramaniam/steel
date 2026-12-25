"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, CheckCircle2, AlertCircle, FileText } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatDateTime, formatMoney, formatQty, PageHeader, Surface, statusVariant } from "@/components/ui/kit";
import type { Quotation, QuotePricePayload } from "@/types/quotation";

const STATUSES = ["all", "REQUESTED", "QUOTED", "ACCEPTED", "REJECTED", "EXPIRED"] as const;

function defaultValidUntil() {
  const d = new Date();
  d.setDate(d.getDate() + 7);
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

export default function AdminQuotationsPage() {
  const [quotes, setQuotes] = useState<Quotation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<(typeof STATUSES)[number]>("all");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [prices, setPrices] = useState<Record<number, string>>({});
  const [validUntil, setValidUntil] = useState(defaultValidUntil());
  const [adminNotes, setAdminNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try { setQuotes(await apiGet<Quotation[]>("/api/v1/quotations")); }
    catch (e) { setError(e instanceof Error ? e.message : "Failed to load quotations."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const p = new URLSearchParams(window.location.search).get("selected");
    if (p) setSelectedId(Number(p));
    load();
  }, [load]);

  const filtered = useMemo(() => filter === "all" ? quotes : quotes.filter((q) => q.status === filter), [quotes, filter]);
  const selected = useMemo(() => quotes.find((q) => q.id === selectedId) ?? filtered[0] ?? null, [quotes, selectedId, filtered]);

  useEffect(() => {
    if (!selected) return;
    const init: Record<number, string> = {};
    selected.items.forEach((it) => { init[it.id] = it.unit_price ?? ""; });
    setPrices(init);
    setValidUntil(selected.valid_until ? selected.valid_until.slice(0, 16) : defaultValidUntil());
    setAdminNotes(selected.admin_notes ?? "");
    setActionError(null); setActionSuccess(null);
  }, [selected?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const submitPricing = async () => {
    if (!selected) return;
    setActionError(null); setActionSuccess(null);
    const items: QuotePricePayload["items"] = [];
    for (const it of selected.items) {
      const raw = prices[it.id];
      const v = Number(raw);
      if (raw === "" || !Number.isFinite(v) || v < 0) { setActionError(`Enter a valid unit price for ${it.product_name}.`); return; }
      items.push({ item_id: it.id, unit_price: v });
    }
    if (!validUntil) { setActionError("Validity date/time is required."); return; }
    setBusy(true);
    try {
      await apiPost<Quotation>(`/api/v1/quotations/${selected.id}/quote`, { valid_until: new Date(validUntil).toISOString(), admin_notes: adminNotes.trim() || undefined, items });
      setActionSuccess(`Quotation ${selected.quote_number} issued to the buyer.`);
      await load();
    } catch (e) { setActionError(e instanceof Error ? e.message : "Failed to issue quotation."); }
    finally { setBusy(false); }
  };

  const reject = async () => {
    if (!selected) return;
    setActionError(null); setActionSuccess(null); setBusy(true);
    try {
      await apiPost(`/api/v1/quotations/${selected.id}/reject`, {});
      setActionSuccess(`Quotation ${selected.quote_number} rejected.`);
      await load();
    } catch (e) { setActionError(e instanceof Error ? e.message : "Failed to reject quotation."); }
    finally { setBusy(false); }
  };

  const subtotalPreview = () => {
    if (!selected) return "—";
    const sum = selected.items.reduce((acc, it) => acc + (Number(prices[it.id]) || 0) * Number(it.requested_quantity), 0);
    return formatMoney(sum, selected.currency);
  };

  return (
    <>
      <PageHeader title="Quotations" description="Review RFQs, issue pricing, and track buyer decisions."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-6 xl:grid-cols-3">
        <Surface className="xl:col-span-1">
          <div className="border-b border-slate-100 px-4 py-4">
            <h2 className="text-sm font-semibold text-[#0b1f33]">Requests</h2>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {STATUSES.map((s) => (
                <button key={s} onClick={() => setFilter(s)} className={`rounded-md px-2.5 py-1 text-[11px] font-semibold ${filter === s ? "bg-[#102a43] text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>{s === "all" ? "All" : s}</button>
              ))}
            </div>
          </div>
          {loading ? <div className="p-8 text-center text-sm text-slate-500">Loading…</div> : filtered.length === 0 ? <EmptyState title="No quotations found" /> : (
            <div className="divide-y divide-slate-100">
              {filtered.map((q) => (
                <button key={q.id} onClick={() => setSelectedId(q.id)} className={`w-full px-4 py-3.5 text-left hover:bg-slate-50 ${selected?.id === q.id ? "bg-[#f0f6f9]" : ""}`}>
                  <div className="flex items-center justify-between gap-2"><span className="text-sm font-semibold text-slate-900">{q.quote_number}</span><Badge variant={statusVariant(q.status)}>{q.status}</Badge></div>
                  <p className="mt-1 text-xs text-slate-600">{q.buyer_company || q.buyer_name}</p>
                  <p className="mt-0.5 text-[11px] text-slate-400">{q.items.length} item(s) · {formatDate(q.created_at)}</p>
                </button>
              ))}
            </div>
          )}
        </Surface>

        <Surface className="xl:col-span-2">
          {!selected ? <EmptyState icon={<FileText className="h-8 w-8" />} title="Select a quotation" description="Choose a request to review and issue pricing." /> : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-6 py-5">
                <div>
                  <div className="flex items-center gap-2"><h2 className="text-base font-semibold text-[#0b1f33]">{selected.quote_number}</h2><Badge variant={statusVariant(selected.status)}>{selected.status}</Badge></div>
                  <p className="mt-1 text-sm text-slate-700">{selected.buyer_name}{selected.buyer_company ? ` · ${selected.buyer_company}` : ""}</p>
                  <p className="text-xs text-slate-500">{selected.buyer_email}{selected.buyer_phone ? ` · ${selected.buyer_phone}` : ""}</p>
                </div>
                <div className="text-xs text-slate-500 sm:text-right">
                  <p>Requested: {formatDateTime(selected.created_at)}</p>
                  {selected.quoted_at && <p>Quoted: {formatDateTime(selected.quoted_at)}</p>}
                  {selected.valid_until && <p>Valid until: {formatDateTime(selected.valid_until)}</p>}
                </div>
              </div>
              <div className="space-y-5 px-6 py-5">
                {selected.notes && <div className="rounded-lg bg-slate-50 px-4 py-3 text-sm text-slate-700"><span className="font-semibold">Buyer note: </span>{selected.notes}</div>}
                <div className="overflow-x-auto rounded-lg border border-slate-200">
                  <table className="w-full">
                    <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Product / spec</th><th className="th text-right">Requested</th><th className="th text-right">Unit price (INR)</th><th className="th text-right">Line total</th></tr></thead>
                    <tbody>
                      {selected.items.map((it) => (
                        <tr key={it.id} className="table-row">
                          <td className="td"><p className="font-medium text-slate-900">{it.product_name}</p><p className="text-xs text-slate-500">{it.grade} · {it.shape || it.category}{[it.finish, it.dimensions || [it.diameter, it.length].filter(Boolean).join(" × ")].filter(Boolean).map((value) => ` · ${value}`).join("")}</p></td>
                          <td className="td text-right font-medium">{formatQty(it.requested_quantity)} {it.unit}</td>
                          <td className="td text-right">
                            {selected.status === "REQUESTED" ? <input type="number" min="0" step="0.01" value={prices[it.id] ?? ""} onChange={(e) => setPrices((p) => ({ ...p, [it.id]: e.target.value }))} className="field ml-auto h-9 w-32 text-right" placeholder="0.00" /> : formatMoney(it.unit_price)}
                          </td>
                          <td className="td text-right font-medium text-slate-900">{selected.status === "REQUESTED" ? formatMoney((Number(prices[it.id]) || 0) * Number(it.requested_quantity)) : formatMoney(it.line_total)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {selected.status === "REQUESTED" && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div><label className="label">Quote valid until *</label><input type="datetime-local" className="field" value={validUntil} onChange={(e) => setValidUntil(e.target.value)} /></div>
                    <div><label className="label">Admin / payment notes</label><input className="field" value={adminNotes} onChange={(e) => setAdminNotes(e.target.value)} placeholder="e.g. Net 7 days, ex-works" /></div>
                  </div>
                )}
                <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                  <div><p className="text-xs text-slate-500">Subtotal</p><p className="text-lg font-semibold text-[#0b1f33]">{selected.status === "REQUESTED" ? subtotalPreview() : formatMoney(selected.subtotal_amount, selected.currency)}</p></div>
                  {selected.status === "REQUESTED" && (
                    <div className="flex gap-2">
                      <button onClick={reject} disabled={busy} className="btn-danger">Reject</button>
                      <button onClick={submitPricing} disabled={busy} className="btn-primary">{busy ? "Issuing…" : "Issue quotation"}</button>
                    </div>
                  )}
                </div>
                {actionError && <Alert><AlertCircle className="mr-2 inline h-4 w-4" />{actionError}</Alert>}
                {actionSuccess && <Alert tone="success"><CheckCircle2 className="mr-2 inline h-4 w-4" />{actionSuccess}</Alert>}
                {selected.order && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
                    <span className="font-semibold">Order confirmed:</span> {selected.order.order_number} · {formatMoney(selected.order.total_amount, selected.order.currency)} · {selected.order.status}
                  </div>
                )}
              </div>
            </>
          )}
        </Surface>
      </div>
    </>
  );
}
