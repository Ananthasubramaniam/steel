"use client";

import { useEffect } from "react";
import { useRouter, useParams } from "next/navigation";

export default function VerifyCertificateRedirectPage() {
  const params = useParams<{ certificate: string }>();
  const router = useRouter();
  useEffect(() => {
    if (params?.certificate) router.replace(`/verify?certificate=${encodeURIComponent(params.certificate)}`);
  }, [params?.certificate, router]);
  return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Verifying certificate…</div>;
}
