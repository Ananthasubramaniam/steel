"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth, type Role } from "@/lib/auth";
import { AppShell, type NavItem } from "@/components/layout/app-shell";

export function PortalGuard({ role, title, subtitle, navigation, children }: {
  role: Role;
  title: string;
  subtitle: string;
  navigation: NavItem[];
  children: React.ReactNode;
}) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
    } else if (user.role !== role) {
      router.replace(user.role === "ADMIN" ? "/admin" : "/portal");
    }
  }, [loading, user, role, router]);

  if (loading || !user || user.role !== role) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Loading workspace…</div>;
  }
  return <AppShell title={title} subtitle={subtitle} navigation={navigation}>{children}</AppShell>;
}
