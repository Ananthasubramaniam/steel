"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function LegacyQuotationsRedirect() {
  const router = useRouter();
  useEffect(() => { router.replace("/admin/quotations"); }, [router]);
  return null;
}
