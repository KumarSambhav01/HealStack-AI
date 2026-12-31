import type { Dashboard, HealingAction, Incident, Reading, Usage } from "@/lib/types";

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

export const getHealingHistory = (signal: AbortSignal) =>
  get<HealingAction[]>("/healing/history", signal);

async function send<T>(method: "POST" | "PUT", url: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the server. Check that it is running.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : `The request failed with status ${response.status}`,
    );
  }
  return data;
}

// Healing goes through this app's own server, which adds the secret key.

export const runHealing = (incidentId: number, action: string) =>
  send<HealingAction>("POST", "/api/healing/run", {
    incident_id: incidentId,
    action_type: action,
  });

export const startScenario = (name: string) =>
  send<{ message: string }>("POST", `/api/healing/scenarios/${name}`, {}).then(
    (result) => result.message,
  );

export const closeIncident = (incidentId: number) =>
  send<Incident>("PUT", `${API_URL}/api/v1/incidents/${incidentId}`, {
    status: "CLOSED",
  });
