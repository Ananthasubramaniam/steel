export interface Product {
  id: number;
  name: string;
  category: string;
  grade: string;
  shape?: string | null;
  finish?: string | null;
  grade_family?: string | null;
  dimensions?: string | null;
  size_range?: string | null;
  tolerance?: string | null;
  processing?: string | null;
  min_order_quantity?: string | null;
  image_key?: string | null;
  diameter: string | null;
  length: string | null;
  unit: string;
  description: string | null;
  created_at: string;
  available_quantity?: string;
}

export interface Warehouse {
  id: number;
  name: string;
  location: string;
  created_at: string;
}

export interface BatchDocument {
  id: number;
  batch_id: number;
  document_type: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  notes: string | null;
  uploaded_at: string;
}

export type BatchStatus = "OPEN" | "CLOSED";

export interface InventoryBatch {
  id: number;
  batch_number: string;
  traceability_code?: string;
  product_id: number;
  warehouse_id: number;
  received_quantity: string;
  available_quantity: string;
  reserved_quantity: string;
  unit: string;
  received_at: string;
  status: BatchStatus;
  product: Pick<Product, "id" | "name" | "category" | "grade" | "diameter" | "length" | "unit" | "shape" | "finish" | "dimensions">;
  warehouse: Pick<Warehouse, "id" | "name" | "location">;
}

export type MovementType =
  | "RECEIPT" | "ISSUE" | "RESERVE" | "RELEASE" | "DISPATCH" | "ADJUSTMENT_IN" | "ADJUSTMENT_OUT";

export interface StockMovement {
  id: number;
  batch_id: number;
  movement_type: MovementType;
  quantity: string;
  reference: string | null;
  notes: string | null;
  created_at: string;
  batch_number: string | null;
}

export interface CreateBatchPayload {
  batch_number: string;
  product_id: number;
  warehouse_id: number;
  received_quantity: number;
  unit: string;
  received_at?: string;
  notes?: string;
}

export interface Customer {
  id: number;
  user_id: number | null;
  name: string;
  company_name: string | null;
  email: string;
  phone: string | null;
  address: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Certificate {
  id: number;
  certificate_number: string;
  order_id: number;
  customer_profile_id: number | null;
  buyer_name: string;
  buyer_company: string | null;
  product_summary: string;
  grade_summary: string;
  shape_summary?: string | null;
  finish_summary?: string | null;
  dimensions_summary?: string | null;
  batch_numbers: string;
  total_quantity: string;
  unit: string;
  order_number: string;
  purchase_date: string;
  pdf_filename: string;
  created_at: string;
}
