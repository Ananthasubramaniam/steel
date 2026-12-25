"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Alert } from "@/components/ui/kit";

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ full_name: "", company_name: "", email: "", phone: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await register(form);
      router.replace("/portal");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#f6f8fa] px-5 py-12">
      <div className="w-full max-w-lg">
        <Link href="/login" className="mb-8 flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0b1f33] text-xs font-bold text-white">TBI</div>
          <span className="font-semibold text-[#0b1f33]">TBI Steel Portal</span>
        </Link>
        <div className="surface p-8">
          <h1 className="text-xl font-semibold text-[#0b1f33]">Create customer account</h1>
          <p className="mt-1 text-sm text-slate-500">Register as a steel buyer to submit RFQs and track orders.</p>
          {error && <div className="mt-5"><Alert>{error}</Alert></div>}
          <form onSubmit={submit} className="mt-6 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Contact name *</label>
              <input className="field" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
            <div>
              <label className="label">Company</label>
              <input className="field" value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
            </div>
            <div>
              <label className="label">Work email *</label>
              <input className="field" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="label">Phone</label>
              <input className="field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="label">Password * (min 6 characters)</label>
              <input className="field" type="password" minLength={6} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <button type="submit" disabled={submitting} className="btn-primary sm:col-span-2">
              {submitting ? "Creating account…" : "Create account"} <ArrowRight className="h-4 w-4" />
            </button>
          </form>
          <p className="mt-5 text-sm text-slate-500">Already have an account? <Link href="/login" className="font-medium text-[#2f6f91] hover:underline">Sign in</Link></p>
        </div>
      </div>
    </div>
  );
}
