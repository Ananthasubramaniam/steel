"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function LegacyMarketplaceRedirect() {
  const router = useRouter();
  useEffect(() => { router.replace("/portal/catalog"); }, [router]);
  return null;
}
