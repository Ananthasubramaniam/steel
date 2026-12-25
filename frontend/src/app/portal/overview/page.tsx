"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, BadgeCheck, Bell, Factory, PackageOpen, ShieldCheck, Store } from "lucide-react";
import { apiGet } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert, Badge, EmptyState, formatDate, formatQty, Surface, statusVariant } from "@/components/ui/kit";
import { imageForProduct, TBI_BRAND } from "@/lib/tbi";
import type { Certificate } from "@/types/inventory";
import type { Order } from "@/types/quotation";

export default function CustomerOverviewPage() {
  const { user } = useAuth();
  const [data, setData] = useState<{ orders: Order[]; certificates: Certificate[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [orders, certificates] = await Promise.all([
        apiGet<Order[]>("/api/v1/orders"),
        apiGet<Certificate[]>("/api/v1/certificates"),
      ]);
      setData({ orders, certificates });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load your portfolio.");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const portfolio = useMemo(() => {
    const orders = data?.orders ?? [];
    const unitTotals = new Map<string, number>();
    for (const order of orders) {
      if (order.status === "CANCELLED") continue;
      for (const item of order.items) {
        unitTotals.set(item.unit, (unitTotals.get(item.unit) ?? 0) + Number(item.quantity || 0));
      }
    }
    const activeOrders = orders.filter((order) => ["RESERVED", "CONFIRMED"].includes(order.status)).length;
    const purchases = orders
      .filter((order) => order.status !== "CANCELLED")
      .flatMap((order) => order.items.map((item) => ({ order, item })))
      .sort((a, b) => new Date(b.order.created_at).getTime() - new Date(a.order.created_at).getTime())
      .slice(0, 4);
    return {
      quantity: Array.from(unitTotals, ([unit, quantity]) => `${formatQty(quantity)} ${unit}`).join(" · ") || "0 MT",
      activeOrders,
      certificates: data?.certificates.length ?? 0,
      purchases,
    };
  }, [data]);

  return (
    <div className="space-y-8">
      {error && <Alert>{error}</Alert>}
      <section className="relative isolate min-h-[330px] overflow-hidden rounded-[28px] bg-[#0b1f33] text-white sm:min-h-[360px]">
        <Image src={TBI_BRAND.barsImage} alt="Finished bright steel bars at Thirupathy Bright Industries" fill priority sizes="(max-width: 1280px) 100vw, 1280px" className="absolute inset-0 -z-20 object-cover object-center" />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#081a2b]/95 via-[#0b1f33]/80 to-[#0b1f33]/20" />
        <div className="flex min-h-[330px] flex-col justify-between gap-10 p-6 sm:min-h-[360px] sm:p-10 lg:p-12">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-[#2f6f91]">
                <Factory className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-semibold">Thirupathy Bright Industries</p>
                <p className="text-xs text-white/65">Customer steel portfolio</p>
              </div>
            </div>
            <Link href="/portal/rfqs" aria-label="View notifications and quotations" className="rounded-full border border-white/20 bg-white/10 p-2.5 text-white transition hover:bg-white/20">
              <Bell className="h-4 w-4" />
            </Link>
          </div>

          <div className="max-w-3xl">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#a9d2e3]">My steel portfolio</p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Welcome, {user?.full_name?.split(" ")[0] ?? "buyer"}.</h1>
            <p className="mt-3 max-w-xl text-sm leading-6 text-white/75">
              Your TBI purchases, order progress and certificates — together in one place.
            </p>
            <div className="mt-8 grid max-w-2xl grid-cols-3 gap-3 border-t border-white/15 pt-5 sm:gap-8">
              <PortfolioMetric label="Purchased quantity" value={data ? portfolio.quantity : "—"} />
              <PortfolioMetric label="Active orders" value={data ? String(portfolio.activeOrders) : "—"} />
              <PortfolioMetric label="Certificates" value={data ? String(portfolio.certificates) : "—"} />
            </div>
          </div>
        </div>
      </section>

      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#52758a]">Your account</p>
          <h2 className="mt-1 text-2xl font-semibold tracking-tight text-[#0b1f33]">Recent purchases</h2>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/portal/catalog" className="btn-primary !rounded-full !px-5"><Store className="h-4 w-4" /> Explore products</Link>
          <Link href="/portal/orders" className="btn-secondary !rounded-full !px-5">My portfolio <ArrowRight className="h-4 w-4" /></Link>
        </div>
      </section>

      {!data ? (
        <Surface className="p-10 text-center text-sm text-slate-500">Loading your purchases…</Surface>
      ) : portfolio.purchases.length === 0 ? (
        <Surface>
          <EmptyState
            icon={<PackageOpen className="h-8 w-8" />}
            title="Your portfolio starts with your first order"
            description="Explore TBI’s bright and black steel bars, or review your quotations as they progress."
          />
          <div className="flex justify-center gap-2 pb-8">
            <Link href="/portal/catalog" className="btn-primary">Explore the catalogue <ArrowRight className="h-4 w-4" /></Link>
            <Link href="/portal/rfqs" className="btn-secondary">View my RFQs</Link>
          </div>
        </Surface>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {portfolio.purchases.map(({ order, item }) => {
            const certificate = data.certificates.find((entry) => entry.order_id === order.id);
            return (
              <Surface key={`${order.id}-${item.id}`} className="group overflow-hidden rounded-2xl border-slate-200/80 shadow-none transition hover:border-[#b8ceda] hover:shadow-[0_12px_36px_rgba(16,42,67,0.08)]">
                <div className="flex gap-4 p-4 sm:p-5">
                  <div className="relative h-24 w-28 shrink-0 overflow-hidden rounded-xl bg-slate-100 sm:h-28 sm:w-36">
                    <Image src={imageForProduct({ shape: item.shape, category: item.category })} alt={item.product_name} fill sizes="144px" className="object-cover transition duration-500 group-hover:scale-105" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant={statusVariant(order.status)}>{order.status}</Badge>
                      {certificate && <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700"><BadgeCheck className="h-3.5 w-3.5" /> Certificate ready</span>}
                    </div>
                    <h3 className="mt-2 truncate text-base font-semibold text-[#0b1f33]">{item.product_name}</h3>
                    <p className="mt-1 text-xs text-slate-600">{item.grade}{item.finish ? ` · ${item.finish}` : ""}</p>
                    <p className="mt-2 text-sm font-medium text-[#23445a]">{formatQty(item.quantity)} {item.unit}</p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-4 py-3 text-xs sm:px-5">
                  <div className="text-slate-500"><span className="font-medium text-slate-700">{order.order_number}</span><span className="mx-2 text-slate-300">·</span>{formatDate(order.created_at)}</div>
                  <div className="flex items-center gap-3">
                    {certificate && <Link href="/portal/certificates" className="inline-flex items-center gap-1 font-medium text-[#2f6f91] hover:underline"><ShieldCheck className="h-3.5 w-3.5" /> Certificate</Link>}
                    <Link href="/portal/orders" className="inline-flex items-center gap-1 font-medium text-[#2f6f91] hover:underline">Order details <ArrowRight className="h-3.5 w-3.5" /></Link>
                  </div>
                </div>
              </Surface>
            );
          })}
        </div>
      )}
    </div>
  );
}

function PortfolioMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <p className="text-[10px] font-medium uppercase tracking-wide text-white/60 sm:text-[11px]">{label}</p>
      <p className="mt-1 truncate text-base font-semibold tracking-tight text-white sm:text-xl">{value}</p>
    </div>
  );
}
