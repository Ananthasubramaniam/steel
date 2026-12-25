"use client";
import { PortalGuard } from "@/components/layout/portal-guard";
import { ADMIN_NAV } from "@/lib/navigation";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <PortalGuard role="ADMIN" title="Admin Operations" subtitle="TBI Management Workspace" navigation={ADMIN_NAV}>
      {children}
    </PortalGuard>
  );
}
