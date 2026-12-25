"use client";

import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Download, ExternalLink, RefreshCw } from "lucide-react";
import { apiDownload, apiGet } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatQty, PageHeader, Surface } from "@/components/ui/kit";
import type { Certificate } from "@/types/inventory";

export default function CustomerCertificatesPage() {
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
      <PageHeader title="My certificates" description="Download your digital Certificates of Purchase and share the public verification link or QR code."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}
      {loading ? <Surface className="p-10 text-center text-sm text-slate-500">Loading certificates…</Surface> : certs.length === 0 ? (
        <Surface><EmptyState icon={<BadgeCheck className="h-8 w-8" />} title="No certificates yet" description="Accept a TBI quotation to confirm an order and receive your certificate." /></Surface>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {certs.map((c) => (
            <Surface key={c.id} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <Badge variant="success">VALID</Badge>
                  <h2 className="mt-2 font-mono text-base font-semibold text-[#0b1f33]">{c.certificate_number}</h2>
                  <p className="text-xs text-slate-500">Issued {formatDate(c.purchase_date)} · Order {c.order_number}</p>
                </div>
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#eef4f8] text-[#2f6f91]"><BadgeCheck className="h-5 w-5" /></div>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
                <div><p className="text-slate-500">Product</p><p className="mt-0.5 font-medium text-slate-900">{c.product_summary}</p></div>
                <div><p className="text-slate-500">Grade</p><p className="mt-0.5 font-medium text-slate-900">{c.grade_summary}</p></div>
                {c.shape_summary && <div><p className="text-slate-500">Shape</p><p className="mt-0.5 font-medium text-slate-900">{c.shape_summary}</p></div>}
                {c.finish_summary && <div><p className="text-slate-500">Finish</p><p className="mt-0.5 font-medium text-slate-900">{c.finish_summary}</p></div>}
                {c.dimensions_summary && <div className="col-span-2"><p className="text-slate-500">Dimensions</p><p className="mt-0.5 font-medium text-slate-900">{c.dimensions_summary}</p></div>}
                <div><p className="text-slate-500">Quantity</p><p className="mt-0.5 font-semibold text-slate-900">{formatQty(c.total_quantity)} {c.unit}</p></div>
                <div><p className="text-slate-500">Batch(es)</p><p className="mt-0.5 font-medium text-slate-900">{c.batch_numbers}</p></div>
              </div>
              <p className="mt-3 text-[11px] text-slate-400">Scan the QR code on the PDF to verify this conventional digital record (no blockchain).</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button onClick={() => download(c)} className="btn-primary btn-sm flex-1"><Download className="h-3.5 w-3.5" /> Download PDF</button>
                <a href={`/verify?certificate=${encodeURIComponent(c.certificate_number)}`} target="_blank" rel="noreferrer" className="btn-secondary btn-sm flex-1"><ExternalLink className="h-3.5 w-3.5" /> Public verification</a>
              </div>
            </Surface>
          ))}
        </div>
      )}
    </>
  );
}
