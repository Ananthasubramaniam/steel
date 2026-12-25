"use client";

import { useEffect } from "react";
import { useRouter, useParams } from "next/navigation";

export default function TraceRedirectPage() {
  const params = useParams<{ code: string }>();
  const router = useRouter();
  useEffect(() => {
    if (params?.code) router.replace(`/verify?code=${encodeURIComponent(params.code)}`);
  }, [params?.code, router]);
  return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Verifying batch…</div>;
}
