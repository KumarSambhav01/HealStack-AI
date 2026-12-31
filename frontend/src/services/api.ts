import type { Dashboard, Incident, Reading, Usage } from "@/lib/types";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    signal,
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`The backend answered ${response.status} for ${path}`);
  }
  return response.json();
}

/** Usage right now. The backend measures for one second before answering. */
export const getLiveUsage = (signal: AbortSignal) =>
  get<Usage>("/monitoring/metrics", signal);

export type Overview = Awaited<ReturnType<typeof getOverview>>;

/** Everything the dashboard shows from the database. */
export async function getOverview(minutes: number, signal: AbortSignal) {
  const [dashboard, readings, incidents] = await Promise.all([
    get<Dashboard>("/monitoring/dashboard", signal),
    get<Reading[]>(`/monitoring/history?limit=${minutes}`, signal),
    get<Incident[]>("/incidents/", signal),
  ]);
  return {
    fetchedAt: Date.now(),
    thresholds: dashboard.thresholds,
    latest: dashboard.latest_metric,
    readings: readings.reverse(), // oldest first, for drawing
    incidents,
  };
}
