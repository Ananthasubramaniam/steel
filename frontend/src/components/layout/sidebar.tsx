"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Package,
  Warehouse,
  FileText,
  ShoppingCart,
  QrCode,
  Settings,
} from "lucide-react";
import { cn } from "@/lib/utils";

const navigation = [
  { name: "Dashboard", href: "/", icon: LayoutDashboard, available: true },
  { name: "Marketplace (RFQ)", href: "/marketplace", icon: ShoppingCart, available: true },
  { name: "Inventory & Batches", href: "/inventory", icon: Warehouse, available: true },
  { name: "Quotations (Admin)", href: "/quotations", icon: FileText, available: true },
  { name: "Products", href: "/products", icon: Package, available: false },
  { name: "Batch Verification", href: "/verify", icon: QrCode, available: false },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 flex-col bg-navy-950 text-white lg:flex">
      <div className="flex h-16 items-center gap-3 border-b border-white/10 px-6">
        <div className="flex h-9 w-9 items-center justify-center rounded bg-[#2f6f91] text-sm font-bold tracking-wide">
          TBI
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold tracking-wide text-white">Steel Portal</p>
          <p className="truncate text-[11px] text-slate-400">Thirupathy Bright Industries</p>
        </div>
      </div>

      <div className="px-4 py-5">
        <p className="px-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
          Operations
        </p>
        <nav className="mt-3 space-y-1">
          {navigation.map((item) => {
            const active = pathname === item.href;
            const Icon = item.icon;
            return (
              <Link
                key={item.name}
                href={item.available ? item.href : "#"}
                aria-disabled={!item.available}
                className={cn(
                  "group flex items-center gap-3 rounded-md px-3 py-2.5 text-sm transition-colors",
                  active
                    ? "bg-white/10 text-white"
                    : "text-slate-300 hover:bg-white/[0.06] hover:text-white",
                  !item.available && "cursor-default opacity-60 hover:bg-transparent hover:text-slate-300"
                )}
                onClick={(e) => {
                  if (!item.available) e.preventDefault();
                }}
              >
                <Icon
                  className={cn(
                    "h-[18px] w-[18px] shrink-0",
                    active ? "text-[#7eb6cf]" : "text-slate-400 group-hover:text-slate-200"
                  )}
                />
                <span className="flex-1">{item.name}</span>
                {!item.available && (
                  <span className="rounded px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-white/10">
                    Soon
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto border-t border-white/10 px-4 py-4">
        <div className="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-slate-300">
          <Settings className="h-[18px] w-[18px] text-slate-400" />
          <span>Settings</span>
          <span className="ml-auto rounded px-1.5 py-0.5 text-[10px] font-medium text-slate-500 ring-1 ring-white/10">
            Soon
          </span>
        </div>
        <div className="mt-4 px-3">
          <p className="text-[11px] text-slate-500">Prototype environment</p>
          <p className="mt-0.5 text-[11px] text-slate-600">v0.1.0 scaffold</p>
        </div>
      </div>
    </aside>
  );
}
