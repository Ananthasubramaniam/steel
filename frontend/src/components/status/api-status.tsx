import { Badge } from "@/components/ui/badge";
import { apiGet, API_BASE_URL } from "@/lib/api";
import type { HealthStatus } from "@/types/api";

export async function ApiStatus() {
  let health: HealthStatus | null = null;
  let error: string | null = null;

  try {
    health = await apiGet<HealthStatus>("/api/v1/health");
  } catch (err) {
    error = err instanceof Error ? err.message : "Unable to reach the API.";
  }

  const online = health?.status === "ok";

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
      <span className="text-steel-600">Backend API</span>
      {online ? (
        <Badge variant="success">Connected</Badge>
      ) : (
        <Badge variant="warning">Not connected</Badge>
      )}
      <span className="text-steel-400">·</span>
      <span className="font-mono text-xs text-steel-500">{API_BASE_URL}</span>
      {health && (
        <>
          <span className="text-steel-400">·</span>
          <span className="text-xs text-steel-500">
            {health.service} ({health.environment})
          </span>
        </>
      )}
      {error && !online && (
        <span className="w-full text-xs text-amber-700">
          {error}. Start the backend to see live data.
        </span>
      )}
    </div>
  );
}
