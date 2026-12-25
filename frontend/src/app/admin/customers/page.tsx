"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus, Users } from "lucide-react";
import { apiGet, apiPatch, apiPost } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, Modal, PageHeader, Surface } from "@/components/ui/kit";
import type { Customer } from "@/types/inventory";

const empty = { name: "", company_name: "", email: "", phone: "", address: "", password: "" };

export default function AdminCustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(empty);
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try { setCustomers(await apiGet<Customer[]>("/api/v1/customers")); }
    catch (e) { setError(e instanceof Error ? e.message : "Failed to load customers."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setFormError(null); setBusy(true);
    try {
      await apiPost<Customer>("/api/v1/customers", form);
      setOpen(false); setForm(empty); await load();
    } catch (err) { setFormError(err instanceof Error ? err.message : "Failed to create customer."); }
    finally { setBusy(false); }
  };

  const toggle = async (c: Customer) => {
    setError(null);
    try { await apiPatch(`/api/v1/customers/${c.id}`, { is_active: !c.is_active }); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Failed to update customer."); }
  };

  return (
    <>
      <PageHeader title="Customers" description="Manage registered buyer accounts and contact records."
        actions={<button onClick={() => { setForm(empty); setFormError(null); setOpen(true); }} className="btn-primary"><Plus className="h-4 w-4" /> Add customer</button>} />
      {error && <Alert>{error}</Alert>}
      <Surface>
        <div className="border-b border-slate-100 px-5 py-4"><h2 className="text-sm font-semibold text-[#0b1f33]">Buyer accounts</h2><p className="mt-0.5 text-xs text-slate-500">{customers.length} customers</p></div>
        {loading ? <div className="p-10 text-center text-sm text-slate-500">Loading customers…</div> : customers.length === 0 ? (
          <EmptyState icon={<Users className="h-8 w-8" />} title="No customers yet" description="Add a customer account or let buyers self-register." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-b border-slate-100 bg-slate-50/70"><tr><th className="th">Contact</th><th className="th">Company</th><th className="th">Email</th><th className="th">Phone</th><th className="th">Status</th><th className="th">Joined</th><th className="th"></th></tr></thead>
              <tbody>
                {customers.map((c) => (
                  <tr key={c.id} className="table-row">
                    <td className="td font-medium text-slate-900">{c.name}</td>
                    <td className="td">{c.company_name || "—"}</td>
                    <td className="td text-slate-600">{c.email}</td>
                    <td className="td text-slate-600">{c.phone || "—"}</td>
                    <td className="td"><Badge variant={c.is_active ? "success" : "warning"}>{c.is_active ? "ACTIVE" : "INACTIVE"}</Badge></td>
                    <td className="td text-slate-500">{formatDate(c.created_at)}</td>
                    <td className="td text-right"><button onClick={() => toggle(c)} className="btn-secondary btn-sm">{c.is_active ? "Deactivate" : "Activate"}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Surface>

      <Modal open={open} onClose={() => setOpen(false)} title="Add customer account">
        <form onSubmit={create} className="grid gap-4 sm:grid-cols-2">
          <div><label className="label">Contact name *</label><input className="field" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div><label className="label">Company</label><input className="field" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} /></div>
          <div><label className="label">Email *</label><input className="field" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Phone</label><input className="field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
          <div className="sm:col-span-2"><label className="label">Address</label><input className="field" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
          <div className="sm:col-span-2"><label className="label">Temporary password * (min 6 characters)</label><input className="field" type="password" minLength={6} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></div>
          {formError && <div className="sm:col-span-2"><Alert>{formError}</Alert></div>}
          <div className="flex justify-end gap-2 sm:col-span-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary">Cancel</button><button className="btn-primary" disabled={busy}>Create customer</button></div>
        </form>
      </Modal>
    </>
  );
}
