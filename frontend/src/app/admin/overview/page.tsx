"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, BadgeCheck, Inbox, Package, Truck, Warehouse } from "lucide-react";
import { apiGet } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatMoney, formatQty, PageHeader, StatCard, Surface, statusVariant } from "@/components/ui/kit";
import { shapeOf } from "@/lib/tbi";
import type { Certificate, InventoryBatch, Product } from "@/types/inventory";
import type { Order, Quotation } from "@/types/quotation";

export default function AdminOverviewPage() {
  const [data, setData] = useState<{ products: Product[]; batches: InventoryBatch[]; quotations: Quotation[]; orders: Order[]; certificates: Certificate[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [products, batches, quotations, orders, certificates] = await Promise.all([
        apiGet<Product[]>("/api/v1/products"),
        apiGet<InventoryBatch[]>("/api/v1/inventory/batches"),
        apiGet<Quotation[]>("/api/v1/quotations"),
        apiGet<Order[]>("/api/v1/orders"),
        apiGet<Certificate[]>("/api/v1/certificates"),
      ]);
      setData({ products, batches, quotations, orders, certificates });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load overview.");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const summary = useMemo(() => {
    if (!data) return null;
    const availableByUnit = new Map<string, number>();
    for (const batch of data.batches) {
      availableByUnit.set(batch.unit, (availableByUnit.get(batch.unit) ?? 0) + Number(batch.available_quantity || 0));
    }
    const pending = data.quotations.filter((quote) => quote.status === "REQUESTED");
    const activeOrders = data.orders.filter((order) => ["RESERVED", "CONFIRMED"].includes(order.status));
    const categoryInventory = new Map<string, Map<string, { available: number; reserved: number }>>();
    for (const batch of data.batches) {
      const product = data.products.find((entry) => entry.id === batch.product_id);
      const category = product ? shapeOf(product) : shapeOf(batch.product);
      const byUnit = categoryInventory.get(category) ?? new Map<string, { available: number; reserved: number }>();
      const quantity = byUnit.get(batch.unit) ?? { available: 0, reserved: 0 };
      quantity.available += Number(batch.available_quantity || 0);
      quantity.reserved += Number(batch.reserved_quantity || 0);
      byUnit.set(batch.unit, quantity);
      categoryInventory.set(category, byUnit);
    }
    return {
      available: Array.from(availableByUnit, ([unit, quantity]) => `${formatQty(quantity)} ${unit}`).join(" · ") || "0 MT",
      pending,
      activeOrders,
      recentOrders: data.orders.slice(0, 5),
      inventory: Array.from(categoryInventory, ([category, values]) => ({ category, values })),
    };
  }, [data]);

  return (
    <>
      <PageHeader title="Operations overview" description="A focused view of the requests, orders and stock that need attention." />
      {error && <Alert>{error}</Alert>}
      {!data || !summary ? (
        <Surface className="p-10 text-center text-sm text-slate-500">Loading operations…</Surface>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Available inventory" value={summary.available} icon={<Warehouse className="h-4 w-4" />} />
            <StatCard label="Pending RFQs" value={summary.pending.length} icon={<Inbox className="h-4 w-4" />} />
            <StatCard label="Active orders" value={summary.activeOrders.length} icon={<Truck className="h-4 w-4" />} />
            <StatCard label="Certificates issued" value={data.certificates.length} icon={<BadgeCheck className="h-4 w-4" />} />
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Surface className="overflow-hidden">
              <PanelHeading title="Pending RFQs" subtitle="Buyer requests requiring a pricing decision" href="/admin/rfqs" />
              {summary.pending.length === 0 ? (
                <EmptyState icon={<Inbox className="h-7 w-7" />} title="No pending RFQs" description="New buyer requests will appear here." />
              ) : (
                <div className="divide-y divide-slate-100">
                  {summary.pending.slice(0, 5).map((quote) => (
                    <Link key={quote.id} href={`/admin/quotations?selected=${quote.id}`} className="flex items-center justify-between gap-4 px-5 py-4 transition hover:bg-slate-50">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-[#102a43]">{quote.buyer_company || quote.buyer_name}</p>
                        <p className="mt-1 text-xs text-slate-500">{quote.quote_number} · {quote.items.length} line(s) · {formatDate(quote.created_at)}</p>
                      </div>
                      <Badge variant="warning">REQUESTED</Badge>
                    </Link>
                  ))}
                </div>
              )}
            </Surface>

            <Surface className="overflow-hidden">
              <PanelHeading title="Recent orders" subtitle="Latest confirmed orders and fulfilment states" href="/admin/orders" />
              {summary.recentOrders.length === 0 ? (
                <EmptyState icon={<Package className="h-7 w-7" />} title="No orders yet" description="Orders appear when a buyer accepts a quotation." />
              ) : (
                <div className="divide-y divide-slate-100">
                  {summary.recentOrders.map((order) => (
                    <Link key={order.id} href="/admin/orders" className="flex items-center justify-between gap-4 px-5 py-4 transition hover:bg-slate-50">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-[#102a43]">{order.order_number}</p>
                        <p className="mt-1 text-xs text-slate-500">{order.items.length} line(s) · {formatDate(order.created_at)} · {formatMoney(order.total_amount, order.currency)}</p>
                      </div>
                      <Badge variant={statusVariant(order.status)}>{order.status}</Badge>
                    </Link>
                  ))}
                </div>
              )}
            </Surface>
          </div>

          <Surface className="overflow-hidden">
            <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-[#102a43]">Inventory by product category</h2>
                <p className="mt-1 text-xs text-slate-500">Current available and reserved quantities from active batch records.</p>
              </div>
              <Link href="/admin/inventory" className="inline-flex items-center gap-1 text-xs font-medium text-[#2f6f91] hover:underline">Open inventory <ArrowRight className="h-3.5 w-3.5" /></Link>
            </div>
            {summary.inventory.length === 0 ? (
              <EmptyState icon={<Warehouse className="h-7 w-7" />} title="No inventory recorded" description="Registered batches will be summarized here." />
            ) : (
              <div className="grid gap-px bg-slate-100 sm:grid-cols-2 xl:grid-cols-3">
                {summary.inventory.map(({ category, values }) => (
                  <div key={category} className="bg-white px-5 py-4">
                    <p className="text-sm font-semibold text-[#102a43]">{category}</p>
                    <div className="mt-3 space-y-1.5">
                      {Array.from(values, ([unit, quantity]) => (
                        <div key={unit} className="flex items-center justify-between gap-3 text-xs">
                          <span className="text-slate-500">Available</span>
                          <span className="font-semibold text-slate-800">{formatQty(quantity.available)} {unit}</span>
                        </div>
                      ))}
                      {Array.from(values, ([unit, quantity]) => (
                        <div key={`reserved-${unit}`} className="flex items-center justify-between gap-3 text-xs">
                          <span className="text-slate-500">Reserved</span>
                          <span className="font-medium text-slate-700">{formatQty(quantity.reserved)} {unit}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Surface>
        </div>
      )}
    </>
  );
}

function PanelHeading({ title, subtitle, href }: { title: string; subtitle: string; href: string }) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
      <div>
        <h2 className="text-sm font-semibold text-[#102a43]">{title}</h2>
        <p className="mt-1 text-xs text-slate-500">{subtitle}</p>
      </div>
      <Link href={href} aria-label={`View ${title}`} className="rounded-full p-2 text-[#2f6f91] transition hover:bg-[#eef4f8]"><ArrowRight className="h-4 w-4" /></Link>
    </div>
  );
}
