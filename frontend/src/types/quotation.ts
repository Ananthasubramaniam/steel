import type { Product } from "./inventory";

export type QuotationStatus = "REQUESTED" | "QUOTED" | "ACCEPTED" | "REJECTED" | "EXPIRED";
export type OrderStatus = "CONFIRMED" | "RESERVED" | "DISPATCHED" | "CANCELLED";

export interface QuotationItem {
  id: number;
  quotation_id: number;
  product_id: number;
  product_name: string;
  category: string;
  grade: string;
  diameter: string | null;
  length: string | null;
  shape?: string | null;
  finish?: string | null;
  dimensions?: string | null;
  unit: string;
  requested_quantity: string;
  unit_price: string | null;
  line_total: string | null;
}

export interface OrderAllocation {
  id: number;
  batch_id: number;
  batch_number: string | null;
  quantity: string;
  status: "RESERVED" | "RELEASED" | "ISSUED";
}

export interface OrderItem {
  id: number;
  order_id: number;
  product_id: number;
  product_name: string;
  category: string;
  grade: string;
  shape?: string | null;
  finish?: string | null;
  dimensions?: string | null;
  unit: string;
  quantity: string;
  unit_price: string;
  line_total: string;
  allocations: OrderAllocation[];
}

export interface Order {
  id: number;
  order_number: string;
  quotation_id: number;
  status: OrderStatus;
  currency: string;
  total_amount: string;
  notes: string | null;
  created_at: string;
  updated_at?: string | null;
  items: OrderItem[];
}

export interface Quotation {
  id: number;
  quote_number: string;
  customer_profile_id: number | null;
  buyer_name: string;
  buyer_company: string | null;
  buyer_email: string;
  buyer_phone: string | null;
  status: QuotationStatus;
  currency: string;
  subtotal_amount: string | null;
  valid_until: string | null;
  notes: string | null;
  admin_notes: string | null;
  created_at: string;
  updated_at: string;
  quoted_at: string | null;
  decided_at: string | null;
  items: QuotationItem[];
  order: Order | null;
}

export interface QuotationCreatePayload {
  buyer_name: string;
  buyer_company?: string;
  buyer_email: string;
  buyer_phone?: string;
  notes?: string;
  items: { product_id: number; quantity: number }[];
}

export interface QuotePricePayload {
  valid_until: string;
  admin_notes?: string;
  items: { item_id: number; unit_price: number }[];
}

export type { Product };
