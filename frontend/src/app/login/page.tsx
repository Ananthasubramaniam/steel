"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { ShieldCheck, ArrowRight, Lock, Mail, Building2, Factory, KeyRound } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { TBI_BRAND, TBI_CERTIFICATIONS, TBI_CREDENTIALS } from "@/lib/tbi";
import { Alert } from "@/components/ui/kit";

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && user) router.replace(user.role === "ADMIN" ? "/admin" : "/portal");
  }, [loading, user, router]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const u = await login(email, password);
      router.replace(u.role === "ADMIN" ? "/admin" : "/portal");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (role: "ADMIN" | "CUSTOMER") => {
    if (role === "ADMIN") { setEmail("admin@tbi.com"); setPassword("Admin@123"); }
    else { setEmail("buyer@acme.com"); setPassword("Customer@123"); }
    setError(null);
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#f6f8fa] lg:flex-row">
      <div className="relative isolate hidden w-1/2 flex-col justify-between overflow-hidden bg-[#0b1f33] p-12 text-white lg:flex">
        <Image src={TBI_BRAND.plantImage} alt="" fill priority sizes="50vw" className="absolute inset-0 -z-20 object-cover" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-br from-[#081a2b]/95 via-[#0b1f33]/85 to-[#153853]/80" />
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-[#2f6f91] text-white">
            <Factory className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <p className="text-base font-semibold">Thirupathy Bright Industries</p>
            <p className="text-xs text-slate-300">Bright & Black Steel Bars · Since 1996</p>
          </div>
        </div>
        <div className="max-w-md">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#b8d7e5]">Built around your steel requirements</p>
          <h1 className="mt-4 text-4xl font-semibold leading-tight tracking-tight">
            A trusted steel partner, now closer to your team.
          </h1>
          <p className="mt-5 text-sm leading-6 text-slate-300">
            Explore TBI’s bright and black bars, request a quotation, and keep orders and purchase certificates close at hand.
          </p>
          <div className="mt-8 grid grid-cols-2 gap-4 border-t border-white/15 pt-6">
            {TBI_CREDENTIALS.slice(0, 3).map((credential) => (
              <div key={credential.label}><p className="text-lg font-semibold text-white">{credential.value}</p><p className="mt-0.5 text-[11px] text-slate-300">{credential.label}</p></div>
            ))}
          </div>
          <div className="mt-5 flex flex-wrap gap-2">{TBI_CERTIFICATIONS.map((cert) => <span key={cert} className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/5 px-3 py-1.5 text-[10px] font-medium text-slate-200"><ShieldCheck className="h-3 w-3 text-[#a9d2e3]" />{cert}</span>)}</div>
        </div>
        <p className="text-xs text-slate-400">Precision bright & black steel bars · {TBI_BRAND.works}</p>
      </div>

      <div className="flex flex-1 items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0b1f33] text-white"><Factory className="h-4 w-4" aria-hidden="true" /></div>
            <span className="font-semibold text-[#0b1f33]">TBI Steel Portal</span>
          </div>
          <h2 className="text-2xl font-semibold tracking-tight text-[#0b1f33]">Sign in to your workspace</h2>
          <p className="mt-1 text-sm text-slate-500">Enter your credentials to continue.</p>

          {error && <div className="mt-5"><Alert>{error}</Alert></div>}

          <form onSubmit={submit} className="mt-7 space-y-4">
            <div>
              <label className="label">Work email</label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input className="field pl-9" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" />
              </div>
            </div>
            <div>
              <label className="label">Password</label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                <input className="field pl-9" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
              </div>
            </div>
            <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
              {submitting ? "Signing in…" : "Sign in"} <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-6 rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Demo accounts</p>
            <div className="mt-3 grid grid-cols-2 gap-2">
              <button type="button" onClick={() => quickFill("ADMIN")} className="btn-secondary btn-sm">
                <KeyRound className="h-3.5 w-3.5" /> Admin
              </button>
              <button type="button" onClick={() => quickFill("CUSTOMER")} className="btn-secondary btn-sm">
                <Building2 className="h-3.5 w-3.5" /> Customer
              </button>
            </div>
            <p className="mt-2 text-[11px] text-slate-500">Click to autofill credentials, then sign in.</p>
          </div>

          <div className="mt-5 flex items-center justify-between text-sm">
            <Link href="/register" className="font-medium text-[#2f6f91] hover:underline">Create customer account</Link>
            <Link href="/verify" className="font-medium text-slate-600 hover:underline">Verify certificate</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
