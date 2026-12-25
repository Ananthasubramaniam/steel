"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Search, ShieldCheck, CheckCircle2, FileCheck2, Layers, AlertCircle, ArrowRight } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Alert, Badge, formatDate, formatQty, Surface } from "@/components/ui/kit";

type PublicCert = {
  certificate_number: string;
  buyer_name: string;
  buyer_company: string | null;
  product_summary: string;
  grade_summary: string;
  shape_summary: string | null;
  finish_summary: string | null;
  dimensions_summary: string | null;
  batch_numbers: string;
  batches: Array<{ batch_number: string; traceability_code: string; product_name: string; grade: string; quantity: string; unit: string; verification_path: string }>;
  total_quantity: string;
  unit: string;
  order_number: string;
  purchase_date: string;
  manufacturer: string;
  status: string;
  verification_method: string;
};

type PublicBatch = {
  traceability_code: string;
  batch_number: string;
  product_name: string;
  grade: string;
  category: string;
  diameter: string | null;
  length: string | null;
  unit: string;
  received_quantity: string;
  status: string;
  received_at: string;
  manufacturer: string;
  documents: Array<{ id: number; document_type: string; filename: string; uploaded_at: string }>;
};

export default function VerifyPage() {
  const [query, setQuery] = useState("");
  const [cert, setCert] = useState<PublicCert | null>(null);
  const [batch, setBatch] = useState<PublicBatch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const initial = params.get("certificate") ?? params.get("code") ?? "";
    if (initial) { setQuery(initial); verify(initial); }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const verify = async (raw: string) => {
    const q = raw.trim();
    if (!q) return;
    setError(null); setCert(null); setBatch(null); setLoading(true);
    try {
      if (q.toUpperCase().startsWith("CERT-")) {
        setCert(await apiGet<PublicCert>(`/api/v1/certificates/public/${encodeURIComponent(q)}`));
      } else {
        setBatch(await apiGet<PublicBatch>(`/api/v1/trace/${encodeURIComponent(q)}`));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Verification failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#f6f8fa]">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-5">
          <Link href="/login" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0b1f33] text-xs font-bold text-white">TBI</div>
            <div>
              <p className="text-sm font-semibold text-[#0b1f33]">TBI Certificate Verification</p>
              <p className="text-[11px] text-slate-500">Thirupathy Bright Industries</p>
            </div>
          </Link>
          <Link href="/login" className="btn-secondary btn-sm">Portal sign in <ArrowRight className="h-3.5 w-3.5" /></Link>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-5 py-10">
        <div className="mb-7 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-[#eaf1f6] text-[#2f6f91]"><ShieldCheck className="h-6 w-6" /></div>
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-[#0b1f33]">Verify a purchase certificate</h1>
          <p className="mt-1 text-sm text-slate-500">Enter the certificate ID or scan the QR code printed on your Certificate of Purchase.</p>
        </div>

        <Surface className="p-5">
          <form onSubmit={(e) => { e.preventDefault(); verify(query); }} className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input className="field pl-9" placeholder="e.g. CERT-2026-00001 or batch traceability code" value={query} onChange={(e) => setQuery(e.target.value)} />
            </div>
            <button type="submit" disabled={loading || !query.trim()} className="btn-primary">{loading ? "Verifying…" : "Verify"}</button>
          </form>
          <p className="mt-2 text-[11px] text-slate-400">Only publicly approved purchase and batch information is displayed. Customer contact details are never shown.</p>
        </Surface>

        {error && <div className="mt-5"><Alert><AlertCircle className="mr-2 inline h-4 w-4" />{error}</Alert></div>}

        {cert && (
          <Surface className="mt-6 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-emerald-200 bg-emerald-50 px-6 py-4">
              <div className="flex items-center gap-2 text-emerald-800">
                <CheckCircle2 className="h-5 w-5" />
                <span className="text-sm font-semibold">Valid Certificate of Purchase</span>
              </div>
              <Badge variant="success">{cert.status}</Badge>
            </div>
            <div className="p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Certificate ID</p>
                  <p className="mt-1 font-mono text-lg font-semibold text-[#0b1f33]">{cert.certificate_number}</p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-500">Issued by</p>
                  <p className="text-sm font-medium text-slate-800">{cert.manufacturer}</p>
                  <p className="mt-0.5 text-xs text-slate-500">{cert.verification_method}</p>
                </div>
              </div>
              <div className="mt-6 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Buyer" value={cert.buyer_company ? `${cert.buyer_name} · ${cert.buyer_company}` : cert.buyer_name} />
                <Field label="Order ID" value={cert.order_number} />
                <Field label="Purchase date" value={formatDate(cert.purchase_date)} />
                <Field label="Product" value={cert.product_summary} />
                <Field label="Grade" value={cert.grade_summary} />
                {cert.shape_summary && <Field label="Shape" value={cert.shape_summary} />}
                {cert.finish_summary && <Field label="Finish" value={cert.finish_summary} />}
                {cert.dimensions_summary && <Field label="Dimensions" value={cert.dimensions_summary} className="sm:col-span-2" />}
                <Field label="Quantity" value={`${formatQty(cert.total_quantity)} ${cert.unit}`} />
                <Field label="Batch number(s)" value={cert.batch_numbers} className="sm:col-span-2" />
              </div>
              {cert.batches?.length > 0 && (
                <div className="mt-6 border-t border-slate-100 pt-5">
                  <p className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500"><Layers className="h-4 w-4" /> Traceable batches</p>
                  <div className="space-y-2">
                    {cert.batches.map((b) => (
                      <button key={b.traceability_code} onClick={() => { setQuery(b.traceability_code); verify(b.traceability_code); }} className="flex w-full items-center justify-between rounded-lg border border-slate-200 px-4 py-3 text-left text-sm hover:bg-slate-50">
                        <div>
                          <p className="font-medium text-slate-900">{b.batch_number} · {b.product_name}</p>
                          <p className="text-xs text-slate-500">{b.grade} · {formatQty(b.quantity)} {b.unit}</p>
                        </div>
                        <ArrowRight className="h-4 w-4 text-slate-400" />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Surface>
        )}

        {batch && (
          <Surface className="mt-6 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-sky-200 bg-sky-50 px-6 py-4">
              <div className="flex items-center gap-2 text-sky-800">
                <FileCheck2 className="h-5 w-5" />
                <span className="text-sm font-semibold">Verified steel batch</span>
              </div>
              <Badge variant="info">{batch.status}</Badge>
            </div>
            <div className="p-6">
              <p className="font-mono text-lg font-semibold text-[#0b1f33]">{batch.batch_number}</p>
              <p className="text-xs text-slate-500">Traceability code: {batch.traceability_code}</p>
              <div className="mt-5 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2 lg:grid-cols-3">
                <Field label="Product" value={batch.product_name} />
                <Field label="Grade" value={batch.grade} />
                <Field label="Category" value={batch.category} />
                <Field label="Dimensions" value={[batch.diameter, batch.length].filter(Boolean).join(" × ") || "—"} />
                <Field label="Received quantity" value={`${formatQty(batch.received_quantity)} ${batch.unit}`} />
                <Field label="Received on" value={formatDate(batch.received_at)} />
                <Field label="Manufacturer" value={batch.manufacturer} className="sm:col-span-2" />
              </div>
            </div>
          </Surface>
        )}
      </main>
    </div>
  );
}

function Field({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={className}>
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-sm font-medium text-slate-900">{value}</p>
    </div>
  );
}
