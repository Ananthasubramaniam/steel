"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (loading) return;
    if (!user) router.replace("/login");
    else router.replace(user.role === "ADMIN" ? "/admin" : "/portal");
  }, [loading, user, router]);
  return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Loading TBI Steel Portal…</div>;
}
