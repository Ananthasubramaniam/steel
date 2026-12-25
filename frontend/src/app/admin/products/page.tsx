"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import { Edit3, Package, Plus, Search } from "lucide-react";
import { apiGet, apiPatch, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatQty, Modal, PageHeader, Surface } from "@/components/ui/kit";
import { FINISHES, GRADE_CATEGORIES, productSpec, SHAPES, SHAPE_MAP, shapeOf } from "@/lib/tbi";
import type { Product } from "@/types/inventory";

type ProductForm = {
  name: string;
  shape: string;
  otherCategory: string;
  finish: string;
  grade: string;
  gradeFamily: string;
  dimensions: string;
  diameter: string;
  length: string;
  sizeRange: string;
  tolerance: string;
  processing: string;
  minOrderQuantity: string;
  unit: string;
  description: string;
};

const emptyForm: ProductForm = {
  name: "", shape: "Round Bars", otherCategory: "", finish: "", grade: "", gradeFamily: "",
  dimensions: "", diameter: "", length: "", sizeRange: "", tolerance: "", processing: "", minOrderQuantity: "", unit: "MT", description: "",
};

function formForProduct(product: Product): ProductForm {
  const mappedShape = SHAPE_MAP[shapeOf(product)] ? shapeOf(product) : "Other / Existing Stock";
  return {
    name: product.name,
    shape: mappedShape,
    otherCategory: mappedShape === "Other / Existing Stock" ? product.category : "",
    finish: product.finish ?? "",
    grade: product.grade,
    gradeFamily: product.grade_family ?? "",
    dimensions: product.dimensions ?? "",
    diameter: product.diameter ?? "",
    length: product.length ?? "",
    sizeRange: product.size_range ?? "",
    tolerance: product.tolerance ?? "",
    processing: product.processing ?? "",
    minOrderQuantity: product.min_order_quantity ?? "",
    unit: product.unit,
    description: product.description ?? "",
  };
}

export default function AdminProductsPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [shapeFilter, setShapeFilter] = useState("all");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [form, setForm] = useState<ProductForm>(emptyForm);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setProducts(await apiGet<Product[]>("/api/v1/products"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load products.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = useMemo(() => products.filter((product) => {
    const spec = productSpec(product);
    const query = search.trim().toLowerCase();
    const matchesText = !query || [product.name, product.category, product.grade, product.grade_family, spec.shape, product.finish, spec.dimensions]
      .filter(Boolean).join(" ").toLowerCase().includes(query);
    return matchesText && (shapeFilter === "all" || spec.shape === shapeFilter);
  }), [products, search, shapeFilter]);

  const openNew = () => {
    setEditing(null);
    setForm(emptyForm);
    setFormError(null);
    setOpen(true);
  };

  const openEdit = (product: Product) => {
    setEditing(product);
    setForm(formForProduct(product));
    setFormError(null);
    setOpen(true);
  };

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError(null);
    setSubmitting(true);
    const category = form.shape === "Other / Existing Stock" ? form.otherCategory.trim() : form.shape;
    const payload = {
      name: form.name.trim(),
      category,
      grade: form.grade.trim(),
      shape: form.shape === "Other / Existing Stock" ? null : form.shape,
      finish: form.finish || null,
      grade_family: form.gradeFamily.trim() || null,
      dimensions: form.dimensions.trim() || null,
      diameter: form.diameter.trim() || null,
      length: form.length.trim() || null,
      size_range: form.sizeRange.trim() || null,
      tolerance: form.tolerance.trim() || null,
      processing: form.processing.trim() || null,
      min_order_quantity: form.minOrderQuantity.trim() || null,
      unit: form.unit.trim() || "MT",
      description: form.description.trim() || null,
      image_key: form.shape === "Other / Existing Stock" ? null : form.shape,
    };
    try {
      if (editing) await apiPatch<Product>(`/api/v1/products/${editing.id}`, payload);
      else await apiPost<Product>("/api/v1/products", payload);
      setOpen(false);
      await load();
    } catch (e) {
      setFormError(e instanceof Error ? e.message : "Failed to save product.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <PageHeader title="Products" description="Configure TBI product families, grades, finishes and specifications. Stock balances are managed through inventory batches."
        actions={<button onClick={openNew} className="btn-primary !rounded-full"><Plus className="h-4 w-4" /> Add product</button>} />
      {error && <Alert>{error}</Alert>}

      <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {SHAPES.map((item) => (
          <button key={item.id} onClick={() => setShapeFilter(shapeFilter === item.id ? "all" : item.id)} className={`group overflow-hidden rounded-2xl border text-left transition ${shapeFilter === item.id ? "border-[#2f6f91] ring-2 ring-[#2f6f91]/15" : "border-slate-200 bg-white hover:border-slate-300"}`}>
            <div className="relative h-24 bg-slate-100"><Image src={item.image} alt="" fill sizes="20vw" className="object-cover transition group-hover:scale-105" /></div>
            <div className="flex items-center justify-between gap-2 px-3 py-2.5">
              <span className="text-xs font-semibold text-[#102a43]">{item.title}</span>
              <span className="text-[11px] text-slate-500">{products.filter((product) => shapeOf(product) === item.id).length}</span>
            </div>
          </button>
        ))}
      </div>

      <Surface className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-sm font-semibold text-[#102a43]">Configured products</h2>
            <p className="mt-1 text-xs text-slate-500">{products.length} product records · quantities are read from inventory batches</p>
          </div>
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input className="field h-9 pl-9" placeholder="Search product, grade, size…" value={search} onChange={(event) => setSearch(event.target.value)} />
          </div>
        </div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading products…</div> : filtered.length === 0 ? (
          <EmptyState icon={<Package className="h-8 w-8" />} title={products.length ? "No matching products" : "No products configured"} description={products.length ? "Try another search or product family." : "Create the first TBI product record to make it available in the customer catalogue."} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Product</th><th className="th">Shape / finish</th><th className="th">Grade</th><th className="th">Dimensions</th><th className="th text-right">Available</th><th className="th">Created</th><th className="th"></th></tr></thead>
              <tbody>
                {filtered.map((product) => {
                  const spec = productSpec(product);
                  return (
                    <tr key={product.id} className="table-row">
                      <td className="td"><p className="font-medium text-slate-900">{product.name}</p>{product.description && <p className="max-w-sm text-xs text-slate-500">{product.description}</p>}</td>
                      <td className="td"><p>{spec.shape}</p><p className="mt-1 text-xs text-slate-500">{product.finish || "Finish not specified"}</p></td>
                      <td className="td"><Badge variant="navy">{product.grade}</Badge>{product.grade_family && <p className="mt-1 text-[11px] text-slate-500">{product.grade_family}</p>}</td>
                      <td className="td text-slate-600">{spec.dimensions || product.size_range || "—"}</td>
                      <td className="td text-right font-medium text-slate-900">{formatQty(product.available_quantity)} {product.unit}</td>
                      <td className="td text-slate-500">{formatDate(product.created_at)}</td>
                      <td className="td text-right"><button onClick={() => openEdit(product)} className="btn-secondary btn-sm !rounded-full"><Edit3 className="h-3.5 w-3.5" /> Edit</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Surface>

      <Modal open={open} onClose={() => setOpen(false)} title={editing ? `Edit ${editing.name}` : "Add TBI product"} wide>
        <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2"><label className="label">Product name *</label><input className="field" required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="e.g. Bright round bar — C45" /></div>
          <div><label className="label">Product shape *</label><select className="field" required value={form.shape} onChange={(event) => setForm({ ...form, shape: event.target.value })}>
            {SHAPES.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}<option value="Other / Existing Stock">Other / existing stock</option>
          </select></div>
          {form.shape === "Other / Existing Stock" && <div><label className="label">Existing category *</label><input className="field" required value={form.otherCategory} onChange={(event) => setForm({ ...form, otherCategory: event.target.value })} /></div>}
          <div><label className="label">Steel grade / specification *</label><input className="field" required value={form.grade} onChange={(event) => setForm({ ...form, grade: event.target.value })} placeholder="Published or customer specification" /></div>
          <div><label className="label">Grade family</label><select className="field" value={form.gradeFamily} onChange={(event) => setForm({ ...form, gradeFamily: event.target.value })}>
            <option value="">Not specified</option>{GRADE_CATEGORIES.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
            {form.gradeFamily && !GRADE_CATEGORIES.some((item) => item.id === form.gradeFamily) && <option value={form.gradeFamily}>{form.gradeFamily}</option>}
          </select></div>
          <div><label className="label">Finish</label><select className="field" value={form.finish} onChange={(event) => setForm({ ...form, finish: event.target.value })}>
            <option value="">Not specified</option>{FINISHES.map((item) => <option key={item} value={item}>{item}</option>)}
          </select></div>
          <div><label className="label">Dimensions / cross-section</label><input className="field" value={form.dimensions} onChange={(event) => setForm({ ...form, dimensions: event.target.value })} placeholder="e.g. 25 mm or 20 × 20 mm" /></div>
          <div><label className="label">Length</label><input className="field" value={form.length} onChange={(event) => setForm({ ...form, length: event.target.value })} placeholder="If specified" /></div>
          <div><label className="label">Published / product size range</label><input className="field" value={form.sizeRange} onChange={(event) => setForm({ ...form, sizeRange: event.target.value })} placeholder="Only enter a verified range" /></div>
          <div><label className="label">Tolerance</label><input className="field" value={form.tolerance} onChange={(event) => setForm({ ...form, tolerance: event.target.value })} placeholder="Only enter when available" /></div>
          <div><label className="label">Minimum order quantity</label><input className="field" value={form.minOrderQuantity} onChange={(event) => setForm({ ...form, minOrderQuantity: event.target.value })} placeholder="If specified" /></div>
          <div><label className="label">Processing requirements</label><input className="field" value={form.processing} onChange={(event) => setForm({ ...form, processing: event.target.value })} placeholder="Per product / customer requirement" /></div>
          <div><label className="label">Diameter (legacy dimension field)</label><input className="field" value={form.diameter} onChange={(event) => setForm({ ...form, diameter: event.target.value })} placeholder="Retain only for existing records" /></div>
          <div><label className="label">Inventory unit *</label><input className="field" required value={form.unit} onChange={(event) => setForm({ ...form, unit: event.target.value })} /></div>
          <div className="sm:col-span-2"><label className="label">Customer-facing description</label><textarea className="field h-20 py-2" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></div>
          <div className="sm:col-span-2 rounded-lg bg-[#eef4f7] px-3 py-2 text-xs leading-5 text-slate-600">Availability is calculated from active inventory batches and cannot be set here. Leave unverified specifications blank.</div>
          {formError && <div className="sm:col-span-2"><Alert>{formError}</Alert></div>}
          <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button type="submit" disabled={submitting} className="btn-primary">{submitting ? "Saving…" : editing ? "Save changes" : "Create product"}</button></div>
        </form>
      </Modal>
    </>
  );
}
