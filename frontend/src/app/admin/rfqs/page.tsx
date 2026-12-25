"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Inbox } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatQty, PageHeader, Surface } from "@/components/ui/kit";
import type { Quotation } from "@/types/quotation";

export default function AdminRfqsPage() {
  const [quotes, setQuotes] = useState<Quotation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try { setQuotes(await apiGet<Quotation[]>("/api/v1/quotations?status=REQUESTED")); }
    catch (e) { setError(e instanceof Error ? e.message : "Failed to load RFQs."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  return (
    <>
      <PageHeader title="RFQ management" description="Incoming buyer requests awaiting TBI pricing review." />
      {error && <Alert>{error}</Alert>}
      <Surface>
        <div className="border-b border-slate-100 px-5 py-4"><h2 className="text-sm font-semibold text-[#0b1f33]">Open requests</h2><p className="mt-0.5 text-xs text-slate-500">{quotes.length} RFQ(s) awaiting quotation</p></div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading RFQs…</div> : quotes.length === 0 ? (
          <EmptyState icon={<Inbox className="h-8 w-8" />} title="No open RFQs" description="Submitted buyer requests will appear here for pricing." />
        ) : (
          <div className="space-y-3 p-5">
            {quotes.map((q) => (
              <div key={q.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2"><p className="text-sm font-semibold text-[#0b1f33]">{q.quote_number}</p><Badge variant="warning">REQUESTED</Badge></div>
                    <p className="mt-1 text-sm text-slate-700">{q.buyer_company || q.buyer_name} <span className="text-slate-400">· {q.buyer_email}</span></p>
                    <p className="mt-0.5 text-xs text-slate-500">Submitted {formatDate(q.created_at)}{q.notes ? ` · Note: ${q.notes}` : ""}</p>
                  </div>
                  <Link href={`/admin/quotations?selected=${q.id}`} className="btn-primary btn-sm">Price quotation <ArrowRight className="h-3.5 w-3.5" /></Link>
                </div>
                <div className="mt-3 overflow-x-auto rounded-md border border-slate-100">
                  <table className="w-full">
                    <thead className="bg-slate-50"><tr><th className="th">Product</th><th className="th">Grade</th><th className="th">Size</th><th className="th text-right">Requested quantity</th></tr></thead>
                    <tbody>{q.items.map((it) => (
                      <tr key={it.id} className="table-row"><td className="td">{it.product_name}</td><td className="td">{it.grade}</td><td className="td text-slate-500">{[it.diameter, it.length].filter(Boolean).join(" × ") || "—"}</td><td className="td text-right font-medium">{formatQty(it.requested_quantity)} {it.unit}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        )}
      </Surface>
    </>
  );
}
