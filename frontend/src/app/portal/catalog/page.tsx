"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, CheckCircle2, ClipboardList, Search, Send, ShieldCheck, SlidersHorizontal, Store, Trash2 } from "lucide-react";
import { apiGet, apiPost } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Badge, EmptyState, formatQty, Modal, Surface } from "@/components/ui/kit";
import { FINISHES, imageForProduct, productSpec, SHAPES, shapeOf, TBI_BRAND } from "@/lib/tbi";
import type { Product } from "@/types/inventory";
import type { Quotation } from "@/types/quotation";

type CartLine = { product: Product; quantity: string };

export default function CustomerCatalogPage() {
  const { user } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [shape, setShape] = useState("all");
  const [grade, setGrade] = useState("all");
  const [finish, setFinish] = useState("all");
  const [dimension, setDimension] = useState("");
  const [availability, setAvailability] = useState("all");
  const [cart, setCart] = useState<CartLine[]>([]);
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setProducts(await apiGet<Product[]>("/api/v1/products"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load catalogue.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const grades = useMemo(() => Array.from(new Set(products.map((product) => product.grade).filter(Boolean))).sort(), [products]);
  const finishes = useMemo(() => Array.from(new Set(products.map((product) => product.finish).filter((value): value is string => Boolean(value)))).sort(), [products]);
  const visibleProducts = useMemo(() => products.filter((product) => {
    const spec = productSpec(product);
    const query = search.trim().toLowerCase();
    const haystack = [product.name, product.category, product.grade, product.grade_family, spec.shape, spec.finish, spec.dimensions, product.length, product.description]
      .filter(Boolean).join(" ").toLowerCase();
    const matchesSearch = !query || haystack.includes(query);
    const matchesShape = shape === "all" || spec.shape === shape;
    const matchesGrade = grade === "all" || product.grade === grade;
    const matchesFinish = finish === "all" || product.finish === finish;
    const matchesDimension = !dimension.trim() || [spec.dimensions, product.size_range].some((value) => value?.toLowerCase().includes(dimension.trim().toLowerCase()));
    const matchesAvailability = availability === "all" || (availability === "available" ? Number(product.available_quantity || 0) > 0 : Number(product.available_quantity || 0) <= 0);
    return matchesSearch && matchesShape && matchesGrade && matchesFinish && matchesDimension && matchesAvailability;
  }), [products, search, shape, grade, finish, dimension, availability]);

  const countForShape = (shapeId: string) => products.filter((product) => shapeOf(product) === shapeId).length;
  const addToCart = (product: Product) => {
    setCart((previous) => previous.some((line) => line.product.id === product.id)
      ? previous
      : [...previous, { product, quantity: "" }]);
    setOpen(true);
    setFormError(null);
  };
  const updateQuantity = (id: number, quantity: string) => setCart((previous) => previous.map((line) => line.product.id === id ? { ...line, quantity } : line));
  const removeLine = (id: number) => setCart((previous) => previous.filter((line) => line.product.id !== id));

  const submitRfq = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);
    const items = cart.map((line) => ({ product_id: line.product.id, quantity: Number(line.quantity) }));
    if (items.some((item) => !Number.isFinite(item.quantity) || item.quantity <= 0)) {
      setFormError("Enter a positive quantity for each selected product.");
      return;
    }
    setBusy(true);
    try {
      const quote = await apiPost<Quotation>("/api/v1/quotations", {
        buyer_name: user?.full_name ?? "",
        buyer_company: user?.company_name ?? null,
        buyer_email: user?.email ?? "",
        buyer_phone: user?.phone ?? null,
        notes: notes.trim() || null,
        items,
      });
      setCart([]);
      setNotes("");
      setOpen(false);
      window.location.assign(`/portal/rfqs?created=${encodeURIComponent(quote.quote_number)}`);
    } catch (e) {
      setFormError(e instanceof Error ? e.message : "Failed to submit RFQ.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-8">
      <section className="relative isolate min-h-[290px] overflow-hidden rounded-[26px] bg-[#102a43] text-white">
        <Image src={TBI_BRAND.plantImage} alt="Thirupathy Bright Industries manufacturing facility" fill priority sizes="(max-width: 1280px) 100vw, 1280px" className="absolute inset-0 -z-20 object-cover object-center" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#081a2b]/95 via-[#0b1f33]/75 to-[#0b1f33]/15" />
        <div className="flex min-h-[290px] flex-col justify-end p-6 sm:p-9 lg:p-11">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#b8d7e5]">TBI steel catalogue</p>
          <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Steel bars, made to your specification.</h1>
          <p className="mt-3 max-w-xl text-sm leading-6 text-white/75">Explore bright and black bars across TBI’s published product shapes. Pricing is provided through a quotation for your exact requirement.</p>
          <div className="mt-6 flex flex-wrap gap-2">
            <a href={TBI_BRAND.contactPage} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-[#102a43] transition hover:bg-[#eaf1f6]">
              Submit custom requirement <ArrowUpRight className="h-4 w-4" />
            </a>
            <Link href="/portal/rfqs" className="inline-flex items-center gap-2 rounded-full border border-white/25 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-white/10">
              <ClipboardList className="h-4 w-4" /> My quotations
            </Link>
          </div>
        </div>
      </section>

      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#52758a]">Browse by shape</p>
            <h2 className="mt-1 text-2xl font-semibold tracking-tight text-[#0b1f33]">Product families</h2>
          </div>
          <p className="max-w-md text-xs leading-5 text-slate-500">Published manufacturing ranges are indicative capabilities. Live availability is shown only when supported by current inventory records.</p>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {SHAPES.map((item) => (
            <button key={item.id} onClick={() => setShape(shape === item.id ? "all" : item.id)} className={`group overflow-hidden rounded-2xl border text-left transition ${shape === item.id ? "border-[#2f6f91] ring-2 ring-[#2f6f91]/15" : "border-slate-200 bg-white hover:border-slate-300"}`}>
              <div className="relative h-32 overflow-hidden bg-slate-100">
                <Image src={item.image} alt={item.title} fill sizes="(max-width: 640px) 100vw, 20vw" className="object-cover transition duration-500 group-hover:scale-105" />
                <span className="absolute right-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-[10px] font-semibold text-[#102a43]">{countForShape(item.id)} configured</span>
              </div>
              <div className="p-3.5">
                <p className="text-sm font-semibold text-[#102a43]">{item.title}</p>
                <p className="mt-1 line-clamp-2 min-h-8 text-[11px] leading-4 text-slate-500">{item.brightRange ? `Bright: ${item.brightRange}` : "Made to reviewed requirement"}{item.blackRange ? ` · Black: ${item.blackRange}` : ""}</p>
              </div>
            </button>
          ))}
        </div>
      </section>

      <section>
        <div className="flex flex-col gap-3 border-b border-slate-200 pb-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#52758a]">TBI configured items</p>
            <h2 className="mt-1 text-2xl font-semibold tracking-tight text-[#0b1f33]">Browse steel products</h2>
          </div>
          {cart.length > 0 && <button onClick={() => { setOpen(true); setFormError(null); }} className="btn-primary !rounded-full"><Send className="h-4 w-4" /> Review RFQ ({cart.length})</button>}
        </div>

        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4">
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[minmax(220px,1.4fr)_repeat(4,minmax(130px,1fr))]">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input className="field pl-9" placeholder="Search shape, grade or dimension" value={search} onChange={(event) => setSearch(event.target.value)} />
            </div>
            <select className="field" value={shape} onChange={(event) => setShape(event.target.value)} aria-label="Filter by shape">
              <option value="all">All shapes</option>{SHAPES.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            </select>
            <select className="field" value={grade} onChange={(event) => setGrade(event.target.value)} aria-label="Filter by grade">
              <option value="all">All grades</option>{grades.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <select className="field" value={finish} onChange={(event) => setFinish(event.target.value)} aria-label="Filter by finish">
              <option value="all">All finishes</option>{finishes.map((item) => <option key={item} value={item}>{item}</option>)}
              {finishes.length === 0 && FINISHES.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>
            <div className="relative">
              <SlidersHorizontal className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input className="field pl-9" placeholder="Dimension" value={dimension} onChange={(event) => setDimension(event.target.value)} />
            </div>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {[["all", "Any availability"], ["available", "In stock"], ["unavailable", "Not currently in stock"]].map(([value, label]) => (
                <button key={value} onClick={() => setAvailability(value)} className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${availability === value ? "bg-[#102a43] text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>{label}</button>
              ))}
            </div>
            <span className="text-xs text-slate-500">{loading ? "Loading catalogue…" : `${visibleProducts.length} configured product${visibleProducts.length === 1 ? "" : "s"}`}</span>
          </div>
        </div>

        {error && <div className="mt-4"><Alert>{error}</Alert></div>}
        {!loading && visibleProducts.length === 0 ? (
          <Surface className="mt-4"><EmptyState icon={<Store className="h-8 w-8" />} title={products.length ? "No products match these filters" : "No products configured yet"} description={products.length ? "Adjust your shape, grade, finish or dimension filters." : "Contact TBI to discuss a product requirement."} /></Surface>
        ) : (
          <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {visibleProducts.map((product) => {
              const spec = productSpec(product);
              const available = Number(product.available_quantity || 0);
              const inCart = cart.some((line) => line.product.id === product.id);
              return (
                <Surface key={product.id} className="group overflow-hidden rounded-2xl border-slate-200/80 shadow-none transition hover:-translate-y-0.5 hover:shadow-[0_12px_36px_rgba(16,42,67,0.08)]">
                  <Link href={`/portal/catalog/${product.id}`} className="block">
                    <div className="relative h-48 overflow-hidden bg-slate-100">
                      <Image src={imageForProduct(product)} alt={product.name} fill sizes="(max-width: 1280px) 50vw, 33vw" className="object-cover transition duration-500 group-hover:scale-[1.03]" />
                      <div className="absolute inset-x-0 bottom-0 flex items-end justify-between gap-2 bg-gradient-to-t from-[#081a2b]/85 to-transparent px-4 pb-4 pt-12">
                        <span className="text-sm font-semibold text-white">{spec.shape}</span>
                        {product.finish && <Badge className="!bg-white/95 !text-[#102a43] !ring-white/20">{product.finish}</Badge>}
                      </div>
                    </div>
                  </Link>
                  <div className="p-4 sm:p-5">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-[#52758a]">{product.grade_family || product.grade}</p>
                        <h3 className="mt-1 truncate text-base font-semibold text-[#102a43]">{product.name}</h3>
                        <p className="mt-1 truncate text-xs text-slate-500">{product.grade}{spec.dimensions ? ` · ${spec.dimensions}` : ""}</p>
                      </div>
                      <span className={`mt-1 inline-flex shrink-0 items-center gap-1 text-[11px] font-medium ${available > 0 ? "text-emerald-700" : "text-slate-500"}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${available > 0 ? "bg-emerald-500" : "bg-slate-300"}`} />
                        {available > 0 ? "In stock" : "No available stock"}
                      </span>
                    </div>
                    <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                      <div>
                        <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">Current inventory</p>
                        <p className="mt-0.5 text-sm font-semibold text-[#102a43]">{available > 0 ? `${formatQty(product.available_quantity)} ${product.unit}` : "Request availability"}</p>
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#2f6f91]">Quotation based <ArrowRight className="h-3.5 w-3.5" /></span>
                    </div>
                    <div className="mt-4 grid grid-cols-2 gap-2">
                      <Link href={`/portal/catalog/${product.id}`} className="btn-secondary btn-sm !rounded-full">Specifications</Link>
                      <button onClick={() => addToCart(product)} disabled={available <= 0} className="btn-primary btn-sm !rounded-full"><Send className="h-3.5 w-3.5" /> {inCart ? "Added" : "Request quote"}</button>
                    </div>
                  </div>
                </Surface>
              );
            })}
          </div>
        )}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#d4e2e9] bg-[#eef4f7] px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-[#2f6f91]"><ShieldCheck className="h-5 w-5" /></div>
          <div><p className="text-sm font-semibold text-[#102a43]">Need a non-standard size or custom profile?</p><p className="mt-0.5 text-xs text-slate-600">TBI reviews custom requirements against drawings, raw material availability and manufacturing feasibility.</p></div>
        </div>
        <a href={TBI_BRAND.contactPage} target="_blank" rel="noreferrer" className="btn-secondary btn-sm !rounded-full">Talk to TBI <ArrowUpRight className="h-3.5 w-3.5" /></a>
      </div>

      <Modal open={open} onClose={() => setOpen(false)} title="Request a quotation" wide>
        <form onSubmit={submitRfq} className="space-y-4">
          <div className="rounded-xl bg-[#eef4f7] px-4 py-3 text-xs leading-5 text-slate-600">
            Your request will be sent to TBI for review. Pricing is quotation-based and is not shown as a fixed catalogue price.
          </div>
          {cart.map((line) => {
            const spec = productSpec(line.product);
            return (
              <div key={line.product.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 p-3">
                <div className="relative h-14 w-16 shrink-0 overflow-hidden rounded-lg bg-slate-100">
                  <Image src={imageForProduct(line.product)} alt="" fill sizes="64px" className="object-cover" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-[#102a43]">{line.product.name}</p>
                  <p className="mt-0.5 text-xs text-slate-500">{line.product.grade}{line.product.finish ? ` · ${line.product.finish}` : ""}{spec.dimensions ? ` · ${spec.dimensions}` : ""}</p>
                  <p className="mt-1 text-[11px] text-slate-500">Available: {formatQty(line.product.available_quantity)} {line.product.unit}{line.product.min_order_quantity ? ` · MOQ ${line.product.min_order_quantity}` : ""}</p>
                </div>
                <div className="flex items-center gap-2">
                  <input type="number" min="0.001" step="0.001" required className="field h-9 w-28 text-right" placeholder="Quantity" value={line.quantity} onChange={(event) => updateQuantity(line.product.id, event.target.value)} />
                  <span className="text-xs text-slate-500">{line.product.unit}</span>
                  <button type="button" onClick={() => removeLine(line.product.id)} aria-label={`Remove ${line.product.name}`} className="rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 className="h-4 w-4" /></button>
                </div>
              </div>
            );
          })}
          <div><label className="label">Dimension, length or delivery requirements</label><textarea className="field h-20 py-2" value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Add any order-specific dimensions or delivery requirements for the TBI team." /></div>
          {formError && <Alert>{formError}</Alert>}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <span className="text-xs text-slate-500">{cart.length} product line(s) · No payment at RFQ stage</span>
            <div className="flex gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button disabled={busy || cart.length === 0} className="btn-primary">{busy ? "Submitting…" : "Submit RFQ"} <CheckCircle2 className="h-4 w-4" /></button></div>
          </div>
        </form>
      </Modal>
    </div>
  );
}
