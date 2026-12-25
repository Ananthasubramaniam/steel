"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Download, Package, RefreshCw, ShieldCheck, Truck } from "lucide-react";
import { apiDownload, apiGet } from "@/lib/api";
import { Alert, Badge, EmptyState, formatDate, formatMoney, formatQty, PageHeader, Surface, statusVariant } from "@/components/ui/kit";
import { imageForProduct } from "@/lib/tbi";
import type { Certificate } from "@/types/inventory";
import type { Order } from "@/types/quotation";

export default function CustomerPortfolioPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [certificates, setCertificates] = useState<Certificate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [customerOrders, customerCertificates] = await Promise.all([
        apiGet<Order[]>("/api/v1/orders"),
        apiGet<Certificate[]>("/api/v1/certificates"),
      ]);
      setOrders(customerOrders);
      setCertificates(customerCertificates);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load your portfolio.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const summary = useMemo(() => {
    const purchasedOrders = orders.filter((order) => order.status !== "CANCELLED");
    const quantity = purchasedOrders.reduce((total, order) => total + order.items.length, 0);
    const active = orders.filter((order) => ["RESERVED", "CONFIRMED"].includes(order.status)).length;
    return { orderCount: purchasedOrders.length, lineCount: quantity, active, certCount: certificates.length };
  }, [orders, certificates]);

  const downloadCertificate = async (certificate: Certificate) => {
    setError(null);
    try {
      await apiDownload(`/api/v1/certificates/${certificate.id}/download`, `${certificate.certificate_number}.pdf`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Certificate download failed.");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="My steel portfolio" description="Your TBI order history, product details, traceable batches and purchase certificates."
        actions={<button onClick={load} className="btn-secondary !rounded-full"><RefreshCw className="h-4 w-4" /> Refresh</button>} />
      {error && <Alert>{error}</Alert>}

      <div className="grid gap-3 sm:grid-cols-3">
        <PortfolioStat label="Orders placed" value={summary.orderCount} />
        <PortfolioStat label="Product lines purchased" value={summary.lineCount} />
        <PortfolioStat label="Certificates available" value={summary.certCount} />
      </div>

      {loading ? <Surface className="p-10 text-center text-sm text-slate-500">Loading your orders…</Surface> : orders.length === 0 ? (
        <Surface>
          <EmptyState icon={<Package className="h-8 w-8" />} title="No purchases yet" description="Your confirmed TBI purchases will appear here with their traceability and certificates." />
          <div className="flex justify-center gap-2 pb-8"><Link href="/portal/catalog" className="btn-primary">Explore products</Link><Link href="/portal/rfqs" className="btn-secondary">View quotations</Link></div>
        </Surface>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => {
            const certificate = certificates.find((entry) => entry.order_id === order.id);
            return (
              <Surface key={order.id} className="overflow-hidden rounded-2xl shadow-none">
                <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-5 py-4 sm:px-6">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-[#102a43]">{order.order_number}</h2>
                      <Badge variant={statusVariant(order.status)}>{order.status}</Badge>
                      {certificate && <Badge variant="success">Certificate ready</Badge>}
                    </div>
                    <p className="mt-1.5 text-xs text-slate-500">Purchased {formatDate(order.created_at)} · {order.items.length} product line(s)</p>
                  </div>
                  <div className="text-right">
                    <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Order total</p>
                    <p className="mt-1 text-base font-semibold text-[#102a43]">{formatMoney(order.total_amount, order.currency)}</p>
                  </div>
                </div>

                <div className="divide-y divide-slate-100">
                  {order.items.map((item) => (
                    <div key={item.id} className="flex flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center sm:px-6">
                      <div className="relative h-24 w-full shrink-0 overflow-hidden rounded-xl bg-slate-100 sm:h-20 sm:w-28">
                        <Image src={imageForProduct({ shape: item.shape, category: item.category })} alt={item.product_name} fill sizes="112px" className="object-cover" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <h3 className="font-semibold text-[#102a43]">{item.product_name}</h3>
                        <p className="mt-1 text-xs text-slate-600">{item.grade}{item.finish ? ` · ${item.finish}` : ""}{item.dimensions ? ` · ${item.dimensions}` : ""}</p>
                        <p className="mt-2 text-sm font-medium text-slate-800">{formatQty(item.quantity)} {item.unit}</p>
                      </div>
                      <div className="min-w-[220px] sm:text-right">
                        <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Associated batches</p>
                        {item.allocations.length ? (
                          <div className="mt-1.5 flex flex-wrap gap-1.5 sm:justify-end">
                            {item.allocations.map((allocation) => (
                              <span key={allocation.id} className="rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-medium text-slate-700">
                                {allocation.batch_number ?? `Batch #${allocation.batch_id}`} · {formatQty(allocation.quantity)} {item.unit}
                              </span>
                            ))}
                          </div>
                        ) : <p className="mt-1 text-xs text-slate-400">No batch allocation recorded</p>}
                      </div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 bg-slate-50/60 px-5 py-3 sm:px-6">
                  <div className="inline-flex items-center gap-2 text-xs text-slate-500"><Truck className="h-4 w-4 text-[#52758a]" /> Order status: <span className="font-semibold text-slate-700">{order.status}</span></div>
                  {certificate ? (
                    <button onClick={() => downloadCertificate(certificate)} className="btn-primary btn-sm !rounded-full"><Download className="h-3.5 w-3.5" /> Download certificate · {certificate.certificate_number}</button>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-xs text-slate-500"><ShieldCheck className="h-4 w-4" /> Certificate not available</span>
                  )}
                </div>
              </Surface>
            );
          })}
        </div>
      )}
    </div>
  );
}

function PortfolioStat({ label, value }: { label: string; value: number }) {
  return <Surface className="rounded-2xl p-4 shadow-none"><p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-2 text-2xl font-semibold tracking-tight text-[#102a43]">{value}</p></Surface>;
}
