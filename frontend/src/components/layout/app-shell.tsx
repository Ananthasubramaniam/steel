"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { LogOut, Menu, X, ShieldCheck, Bell, Building2, Factory } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/lib/auth";

export interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function AppShell({ title, subtitle, navigation, children }: {
  title: string;
  subtitle: string;
  navigation: NavItem[];
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const home = user?.role === "ADMIN" ? "/admin" : "/portal";
  const isCustomer = user?.role === "CUSTOMER";
  const initials = (user?.full_name ?? "TBI")
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

  const handleLogout = () => {
    logout();
    router.push("/login");
  };

  const sidebar = (
    <div className="flex h-full flex-col bg-[#0b1f33] text-white">
      <Link href={home} className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#2f6f91] text-white">
          <Factory className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold tracking-tight">{isCustomer ? "TBI Steel" : "TBI Operations"}</p>
          <p className="truncate text-[11px] text-slate-400">{isCustomer ? "Customer portfolio" : title}</p>
        </div>
      </Link>

      <div className="px-3 py-5">
        <p className="px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">{isCustomer ? "Your account" : "Operations"}</p>
        <nav className="mt-3 space-y-1">
          {navigation.map((item) => {
            const active = pathname === item.href || (item.href !== home && pathname.startsWith(item.href + "/"));
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  active ? "bg-white/10 text-white" : "text-slate-300 hover:bg-white/[0.06] hover:text-white"
                )}
              >
                <Icon className={cn("h-[18px] w-[18px] shrink-0", active ? "text-[#8cc5de]" : "text-slate-400")} />
                <span className="flex-1">{item.name}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto border-t border-white/10 px-4 py-4">
        <Link href="/verify" className="flex items-center gap-2 rounded-lg px-2 py-2 text-xs text-slate-300 hover:bg-white/[0.06] hover:text-white">
          <ShieldCheck className="h-4 w-4 text-[#8cc5de]" />
          <span className="flex-1">Public verification</span>
        </Link>
        <div className="mt-3 flex items-center gap-3 rounded-lg bg-white/[0.04] px-3 py-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#2f6f91] text-xs font-semibold">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium text-white">{user?.full_name}</p>
            <p className="truncate text-[10px] text-slate-400">{user?.company_name || (isCustomer ? "Customer account" : "Administrator")}</p>
          </div>
          <button onClick={handleLogout} title="Sign out" className="rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#f6f8fa]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 lg:block">{sidebar}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/40" onClick={() => setMobileOpen(false)} />
          <aside className="relative h-full w-64">{sidebar}</aside>
          <button onClick={() => setMobileOpen(false)} className="absolute right-4 top-4 rounded-lg bg-white p-2 text-slate-700"><X className="h-5 w-5" /></button>
        </div>
      )}
      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <button onClick={() => setMobileOpen(true)} className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden" aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <div className="flex items-center gap-2 text-sm">
            <Building2 className="h-4 w-4 text-[#2f6f91]" />
            <span className="font-medium text-[#0b1f33]">{subtitle}</span>
          </div>
          <div className="ml-auto flex items-center gap-3">
            {isCustomer && (
              <Link href="/portal/rfqs" aria-label="View RFQs and quotations" className="rounded-full p-2 text-slate-500 transition hover:bg-slate-100 hover:text-[#102a43]">
                <Bell className="h-4 w-4" />
              </Link>
            )}
            <span className="hidden rounded-full bg-[#eef4f8] px-3 py-1.5 text-[11px] font-semibold text-[#102a43] sm:inline-block">
              {isCustomer ? "CUSTOMER PORTAL" : "ADMIN PORTAL"}
            </span>
            <div className="hidden text-right md:block">
              <p className="text-xs font-semibold text-[#102a43]">{user?.full_name}</p>
              <p className="max-w-40 truncate text-[10px] text-slate-500">{user?.company_name || user?.email}</p>
            </div>
            <div className="hidden h-8 w-8 items-center justify-center rounded-full bg-[#102a43] text-[10px] font-semibold text-white sm:flex">{initials}</div>
          </div>
        </header>
        <main className="mx-auto max-w-[1400px] px-4 py-7 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
