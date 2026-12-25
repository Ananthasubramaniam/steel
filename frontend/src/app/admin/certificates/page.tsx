"use client";

import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Download, ExternalLink, RefreshCw } from "lucide-react";
import { apiDownload, apiGet } from "@/lib/api";
import { Alert, EmptyState, formatDate, formatDateTime, formatQty, PageHeader, Surface } from "@/components/ui/kit";
import type { Certificate } from "@/types/inventory";

export default function AdminCertificatesPage() {
  const [certs, setCerts] = useState<Certificate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try { setCerts(await apiGet<Certificate[]>("/api/v1/certificates")); }
    catch (e) { setError(e instanceof Error ? e.message : "Failed to load certificates."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const download = async (c: Certificate) => {
    setError(null);
    try { await apiDownload(`/api/v1/certificates/${c.id}/download`, `${c.certificate_number}.pdf`); }
    catch (e) { setError(e instanceof Error ? e.message : "Download failed."); }
  };

  return (
    <>
      <PageHeader title="Certificates" description="Digital Certificates of Purchase issued for confirmed orders, with public QR verification."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}
      <Surface>
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-sm font-semibold text-[#0b1f33]">Issued certificates</h2>
          <p className="mt-0.5 text-xs text-slate-500">{certs.length} certificate(s) · Conventional digital records with QR verification, no blockchain claim</p>
        </div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading certificates…</div> : certs.length === 0 ? (
          <EmptyState icon={<BadgeCheck className="h-8 w-8" />} title="No certificates issued yet" description="Certificates are generated automatically when a quotation is accepted." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50/70">
                <tr><th className="th">Certificate ID</th><th className="th">Order ID</th><th className="th">Buyer</th><th className="th">Product / Grade</th><th className="th">Batch(es)</th><th className="th text-right">Quantity</th><th className="th">Issued</th><th className="th"></th></tr>
              </thead>
              <tbody>
                {certs.map((c) => (
                  <tr key={c.id} className="table-row">
                    <td className="td"><span className="font-mono font-medium text-[#0b1f33]">{c.certificate_number}</span></td>
                    <td className="td font-medium text-slate-900">{c.order_number}</td>
                    <td className="td">{c.buyer_company || c.buyer_name}<p className="text-xs text-slate-500">{c.buyer_name}</p></td>
                    <td className="td">{c.product_summary}<p className="text-xs text-slate-500">{c.grade_summary}{c.finish_summary ? ` · ${c.finish_summary}` : ""}{c.dimensions_summary ? ` · ${c.dimensions_summary}` : ""}</p></td>
                    <td className="td text-xs text-slate-600">{c.batch_numbers}</td>
                    <td className="td text-right font-medium">{formatQty(c.total_quantity)} {c.unit}</td>
                    <td className="td text-slate-500">{formatDate(c.purchase_date)}<p className="text-[11px] text-slate-400">{formatDateTime(c.created_at)}</p></td>
                    <td className="td">
                      <div className="flex items-center justify-end gap-2">
                        <a href={`/verify?certificate=${encodeURIComponent(c.certificate_number)}`} target="_blank" rel="noreferrer" className="btn-secondary btn-sm"><ExternalLink className="h-3.5 w-3.5" /> Verify</a>
                        <button onClick={() => download(c)} className="btn-primary btn-sm"><Download className="h-3.5 w-3.5" /> PDF</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Surface>
    </>
  );
}
