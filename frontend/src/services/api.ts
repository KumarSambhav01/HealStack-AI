import type {
  Anomaly,
  ContainerList,
  Dashboard,
  HealingAction,
  HealingSummary,
  Incident,
  Reading,
  TimelineEvent,
  Usage,
} from "@/lib/types";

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

export type UsageHistory = Awaited<ReturnType<typeof getUsageHistory>>;

export async function getUsageHistory(minutes: number, signal: AbortSignal) {
  const [dashboard, readings, anomalies] = await Promise.all([
    get<Dashboard>("/monitoring/dashboard", signal),
    get<Reading[]>(`/monitoring/history?limit=${minutes}`, signal),
    get<Anomaly[]>("/anomalies/?limit=200", signal),
  ]);
  return {
    fetchedAt: Date.now(),
    thresholds: dashboard.thresholds,
    latest: dashboard.latest_metric,
    readings: readings.reverse(), // oldest first, for drawing
    anomalies,
  };
}

export type SystemState = Awaited<ReturnType<typeof getSystemState>>;

/** What every page needs: the incidents and how healing is doing. */
export async function getSystemState(signal: AbortSignal) {
  const [incidents, healing] = await Promise.all([
    get<Incident[]>("/incidents/", signal),
    get<HealingSummary>("/healing/summary", signal),
  ]);
  return { fetchedAt: Date.now(), incidents, healing };
}

export const getTimeline = (incidentId: number, signal: AbortSignal) =>
  get<TimelineEvent[]>(`/incidents/${incidentId}/timeline`, signal);

export const getContainers = (signal: AbortSignal) =>
  get<ContainerList>("/containers/", signal);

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

export const setAutomaticHealing = (automatic: boolean) =>
  send<{ automatic: boolean }>("PUT", "/api/healing/settings", { automatic });

export const closeIncident = (incidentId: number) =>
  send<Incident>("PUT", `${API_URL}/api/v1/incidents/${incidentId}`, {
    status: "CLOSED",
  });
