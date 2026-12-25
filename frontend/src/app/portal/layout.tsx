"use client";
import { PortalGuard } from "@/components/layout/portal-guard";
import { CUSTOMER_NAV } from "@/lib/navigation";

export default function PortalLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalGuard role="CUSTOMER" title="Buyer Portal" subtitle="Customer Procurement Workspace" navigation={CUSTOMER_NAV}>
      {children}
    </PortalGuard>
  );
}
