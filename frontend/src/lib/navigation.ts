import {
  LayoutDashboard, Package, Warehouse, Layers, Users, Inbox, FileText, ShoppingCart, BadgeCheck,
  Store, ClipboardList, Truck, ShieldCheck,
} from "lucide-react";
import type { NavItem } from "@/components/layout/app-shell";

export const ADMIN_NAV: NavItem[] = [
  { name: "Overview", href: "/admin/overview", icon: LayoutDashboard },
  { name: "Products", href: "/admin/products", icon: Package },
  { name: "Inventory", href: "/admin/inventory", icon: Warehouse },
  { name: "Batches", href: "/admin/batches", icon: Layers },
  { name: "Customers", href: "/admin/customers", icon: Users },
  { name: "RFQs", href: "/admin/rfqs", icon: Inbox },
  { name: "Quotations", href: "/admin/quotations", icon: FileText },
  { name: "Orders", href: "/admin/orders", icon: ShoppingCart },
  { name: "Certificates", href: "/admin/certificates", icon: BadgeCheck },
];

export const CUSTOMER_NAV: NavItem[] = [
  { name: "Overview", href: "/portal/overview", icon: LayoutDashboard },
  { name: "Steel Catalogue", href: "/portal/catalog", icon: Store },
  { name: "My RFQs & Quotations", href: "/portal/rfqs", icon: ClipboardList },
  { name: "My Portfolio", href: "/portal/orders", icon: Truck },
  { name: "Certificates", href: "/portal/certificates", icon: ShieldCheck },
];
