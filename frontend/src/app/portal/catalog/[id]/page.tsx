"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, ArrowUpRight, CheckCircle2, FileText, ShieldCheck } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Badge, formatQty, Surface } from "@/components/ui/kit";
import { GRADE_CATEGORIES, imageForProduct, productSpec, TBI_BRAND } from "@/lib/tbi";
import type { Product } from "@/types/inventory";
import type { Quotation } from "@/types/quotation";

export default function CustomerProductDetailsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [product, setProduct] = useState<Product | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [quantity, setQuantity] = useState("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const products = await apiGet<Product[]>("/api/v1/products");
      const found = products.find((entry) => String(entry.id) === params.id);
      if (!found) throw new Error("Product not found.");
      setProduct(found);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load product.");
    } finally {
      setLoading(false);
    }
  }, [params.id]);

  useEffect(() => { load(); }, [load]);

  const spec = useMemo(() => product ? productSpec(product) : null, [product]);
  const gradeInfo = useMemo(() => {
    if (!product) return undefined;
    const family = product.grade_family?.toLowerCase();
    return GRADE_CATEGORIES.find((entry) => entry.id.toLowerCase() === family)
      ?? GRADE_CATEGORIES.find((entry) => product.grade.toLowerCase().includes(entry.id.toLowerCase()));
  }, [product]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!product) return;
    setError(null);
    setBusy(true);
    try {
      const quote = await apiPost<Quotation>("/api/v1/quotations", {
        buyer_name: user?.full_name ?? "",
        buyer_company: user?.company_name ?? null,
        buyer_email: user?.email ?? "",
        buyer_phone: user?.phone ?? null,
        notes: notes.trim() || null,
        items: [{ product_id: product.id, quantity: Number(quantity) }],
      });
      router.push(`/portal/rfqs?created=${encodeURIComponent(quote.quote_number)}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to submit RFQ.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <Surface className="p-10 text-center text-sm text-slate-500">Loading product details…</Surface>;
  if (!product || !spec) {
    return <><Alert>{error ?? "Product not found."}</Alert><Link href="/portal/catalog" className="btn-secondary mt-4">Back to catalogue</Link></>;
  }

  const available = Number(product.available_quantity || 0);
  const publishedRange = product.size_range ?? (
    product.finish === "Black (Hot Rolled)"
      ? spec.shapeSpec?.blackRange
      : product.finish === "Bright (Cold Drawn)"
        ? spec.shapeSpec?.brightRange
        : null
  );

  return (
    <div className="space-y-5">
      <Link href="/portal/catalog" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 transition hover:text-[#2f6f91]"><ArrowLeft className="h-4 w-4" /> Back to catalogue</Link>
      {error && <Alert>{error}</Alert>}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(330px,0.65fr)]">
        <div className="space-y-5">
          <section className="relative isolate min-h-[360px] overflow-hidden rounded-[26px] bg-[#102a43] text-white sm:min-h-[440px]">
            <Image src={imageForProduct(product)} alt={product.name} fill priority sizes="(max-width: 1280px) 100vw, 65vw" className="absolute inset-0 -z-20 object-cover" />
            <div className="absolute inset-0 -z-10 bg-gradient-to-t from-[#081a2b]/95 via-[#081a2b]/35 to-transparent" />
            <div className="absolute inset-x-0 bottom-0 p-6 sm:p-9">
              <div className="flex flex-wrap gap-2">
                <Badge className="!bg-white/95 !text-[#102a43] !ring-white/20">{spec.shape}</Badge>
                {product.finish && <Badge className="!bg-white/95 !text-[#102a43] !ring-white/20">{product.finish}</Badge>}
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-[0.18em] text-[#c2dbe7]">{product.grade_family || product.grade}</p>
              <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{product.name}</h1>
              <p className="mt-2 text-sm text-white/75">{product.grade}{spec.dimensions ? ` · ${spec.dimensions}` : ""}</p>
            </div>
          </section>

          <Surface className="rounded-2xl p-5 sm:p-6">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#eef4f7] text-[#2f6f91]"><FileText className="h-5 w-5" /></div>
              <div>
                <h2 className="text-base font-semibold text-[#102a43]">Technical specifications</h2>
                <p className="mt-1 text-xs leading-5 text-slate-500">{product.description || spec.shapeSpec?.description}</p>
              </div>
            </div>
            <div className="mt-5 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2">
              <Spec label="Product shape" value={spec.shape} />
              <Spec label="Steel grade" value={product.grade_family ? `${product.grade_family} · ${product.grade}` : product.grade} />
              <Spec label="Finish" value={product.finish || "Confirm with TBI in quotation"} />
              <Spec label="Dimensions" value={spec.dimensions || "Specify your required dimensions"} />
              <Spec label="Published size range" value={publishedRange ? `${publishedRange} · subject to review` : "Discuss with TBI"} />
              <Spec label="Length" value={product.length || "Specify in your requirement"} />
              <Spec label="Tolerance" value={product.tolerance || "Specify in your requirement"} />
              <Spec label="Minimum order quantity" value={product.min_order_quantity || "Confirm with TBI"} />
              <Spec label="Processing requirement" value={product.processing || "Specify in your requirement"} />
              <Spec label="Current available stock" value={available > 0 ? `${formatQty(product.available_quantity)} ${product.unit}` : "No available stock recorded"} />
            </div>
            {gradeInfo && (
              <div className="mt-5 border-t border-slate-100 pt-5">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Published {gradeInfo.title} grade references</h3>
                <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {Object.entries(gradeInfo.standards).filter(([, values]) => values !== "—").map(([standard, values]) => (
                    <div key={standard} className="rounded-xl bg-slate-50 p-3">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{standard}</p>
                      <p className="mt-1 text-xs leading-5 text-slate-700">{values}</p>
                    </div>
                  ))}
                </div>
                <p className="mt-2 text-[10px] leading-4 text-slate-400">Grade references are from TBI’s published catalogue. Confirm exact standard and specification in the quotation.</p>
              </div>
            )}
          </Surface>
        </div>

        <aside className="space-y-4">
          <Surface className="rounded-2xl p-5 sm:p-6">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-[#102a43]">Request a quotation</h2>
              <Badge variant={available > 0 ? "success" : "neutral"}>{available > 0 ? "Available" : "Availability by request"}</Badge>
            </div>
            <p className="mt-2 text-sm leading-6 text-slate-500">TBI will review your selected grade, finish and quantity, then provide commercial pricing for your requirement.</p>
            {available > 0 ? (
              <form onSubmit={submit} className="mt-5 space-y-4">
                <div className="rounded-xl bg-[#f4f7f8] p-4 text-xs leading-5 text-slate-600">
                  <p><span className="font-semibold text-slate-800">Grade:</span> {product.grade}</p>
                  <p><span className="font-semibold text-slate-800">Finish:</span> {product.finish || "Not specified"}</p>
                  <p><span className="font-semibold text-slate-800">Dimensions:</span> {spec.dimensions || "Not specified"}</p>
                  <p><span className="font-semibold text-slate-800">Stock on record:</span> {formatQty(product.available_quantity)} {product.unit}</p>
                </div>
                <div>
                  <label className="label">Required quantity ({product.unit}) *</label>
                  <input className="field" type="number" min="0.001" step="0.001" required value={quantity} onChange={(event) => setQuantity(event.target.value)} placeholder="Enter quantity" />
                  {product.min_order_quantity && <p className="mt-1 text-[11px] text-slate-500">Minimum order: {product.min_order_quantity}</p>}
                </div>
                <div><label className="label">Dimension, length or delivery notes</label><textarea className="field h-24 py-2" value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Share order-specific specifications or delivery requirements." /></div>
                <button disabled={busy} className="btn-primary w-full !rounded-full py-3">{busy ? "Submitting…" : "Submit RFQ"} <CheckCircle2 className="h-4 w-4" /></button>
                <p className="flex items-center justify-center gap-1.5 text-[11px] text-slate-500"><ShieldCheck className="h-3.5 w-3.5 text-emerald-600" /> No payment is taken at RFQ stage.</p>
              </form>
            ) : (
              <div className="mt-5 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-sm font-medium text-[#102a43]">Stock is not currently recorded for this item.</p>
                <p className="text-xs leading-5 text-slate-500">Contact TBI to discuss availability or a custom requirement. No stock or price is assumed here.</p>
                <a href={TBI_BRAND.contactPage} target="_blank" rel="noreferrer" className="btn-primary w-full !rounded-full">Contact TBI <ArrowUpRight className="h-4 w-4" /></a>
              </div>
            )}
          </Surface>
          <div className="rounded-2xl border border-[#d4e2e9] bg-[#eef4f7] p-5">
            <p className="text-sm font-semibold text-[#102a43]">Made to specification</p>
            <p className="mt-1 text-xs leading-5 text-slate-600">Custom sizes, lengths and profiles may be evaluated subject to raw material availability, MOQ and production feasibility.</p>
            <a href={TBI_BRAND.contactPage} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#2f6f91] hover:underline">Submit a custom requirement <ArrowUpRight className="h-3.5 w-3.5" /></a>
          </div>
        </aside>
      </div>
    </div>
  );
}

function Spec({ label, value }: { label: string; value: string }) {
  return <div><p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 text-sm font-medium text-slate-800">{value}</p></div>;
}
