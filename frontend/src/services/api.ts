import { isPublic } from "@/lib/pages";
import type {
  Account,
  AlertInfo,
  Anomaly,
  Backend,
  BackendDetails,
  Computer,
  ContainerList,
  Dashboard,
  HealingAction,
  HealingSummary,
  Incident,
  Reading,
  SiteOptions,
  SiteUser,
  TimelineEvent,
  Usage,
  User,
} from "@/lib/types";

const API = "/api/v1";

/** The session has ended, so go to the login page. */
function requireLogin(response: Response) {
  if (response.status === 401 && !isPublic(window.location.pathname)) {
    window.location.assign("/login");
  }
}

export class NotFound extends Error {}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    signal,
    cache: "no-store",
  });
  requireLogin(response);
  if (response.status === 404) throw new NotFound(path);
  if (!response.ok) {
    throw new Error(`The backend answered ${response.status} for ${path}`);
  }
  return response.json();
}

/** Usage right now. The backend measures for one second before answering. */
export const getLiveUsage = (signal: AbortSignal) =>
  get<Usage>("/monitoring/metrics", signal);

export type UsageHistory = Awaited<ReturnType<typeof getUsageHistory>>;

export async function getUsageHistory(
  computerId: number,
  minutes: number,
  signal: AbortSignal,
) {
  const computer = `computer_id=${computerId}`;
  const [dashboard, readings, anomalies] = await Promise.all([
    get<Dashboard>(`/monitoring/dashboard?${computer}`, signal),
    get<Reading[]>(`/monitoring/history?${computer}&limit=${minutes}`, signal),
    get<Anomaly[]>(`/anomalies/?${computer}&limit=200`, signal),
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

/** What every page needs: incidents, computers and how healing is doing. */
export async function getSystemState(signal: AbortSignal) {
  const [incidents, healing, computers] = await Promise.all([
    get<Incident[]>("/incidents/", signal),
    get<HealingSummary>("/healing/summary", signal),
    get<Computer[]>("/computers/", signal),
  ]);
  return { fetchedAt: Date.now(), incidents, healing, computers };
}

export const getTimeline = (incidentId: number, signal: AbortSignal) =>
  get<TimelineEvent[]>(`/incidents/${incidentId}/timeline`, signal);

export const getContainers = (signal: AbortSignal) =>
  get<ContainerList>("/containers/", signal);

export const getHealingHistory = (signal: AbortSignal) =>
  get<HealingAction[]>("/healing/history", signal);

export const getSettings = (signal: AbortSignal) =>
  get<{ alert_channels: string[]; recent_alerts: AlertInfo[]; ai_model: string | null }>(
    "/system/",
    signal,
  );

async function send<T>(
  method: "POST" | "PUT" | "DELETE",
  path: string,
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API}${path}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach HealStack. Check that it is running.");
  }
  requireLogin(response);
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : response.status === 500
          ? "Can't reach the backend. Check that it is running."
          : `The request failed with status ${response.status}`,
    );
  }
  return data;
}

export const signIn = (username: string, password: string) =>
  send<null>("POST", "/auth/login", { username, password });

export async function signOut() {
  await send("POST", "/auth/logout");
  window.location.assign("/login");
}

export const runHealing = (incidentId: number, action: string) =>
  send<HealingAction>("POST", "/healing/run", {
    incident_id: incidentId,
    action_type: action,
  });

export const startScenario = (name: string) =>
  send<{ message: string }>("POST", `/healing/scenarios/${name}`).then(
    (result) => result.message,
  );

export const setAutomaticHealing = (automatic: boolean) =>
  send<{ automatic: boolean }>("PUT", "/healing/settings", { automatic });

export const closeIncident = (incidentId: number) =>
  send<Incident>("PUT", `/incidents/${incidentId}`, { status: "CLOSED" });

export const writeSummary = (incidentId: number) =>
  send<unknown>("POST", `/incidents/${incidentId}/summary`);

export const addComputer = (name: string) =>
  send<{ id: number; name: string; token: string }>("POST", "/computers/", { name });

export const removeComputer = (computerId: number) =>
  send<null>("DELETE", `/computers/${computerId}`);

/** The problem for each channel, or an empty text if the message was sent. */
export const sendTestAlerts = () =>
  send<Record<string, string>>("POST", "/system/alerts/test");

// Accounts

export const getUser = (signal: AbortSignal) => get<User>("/auth/me", signal);

export const getOptions = () => get<SiteOptions>("/auth/options");

export const signUp = (email: string, password: string) =>
  send<null>("POST", "/auth/sign-up", { email, password });

export const confirmSignUp = (token: string) =>
  send<{ email: string }>("POST", "/auth/confirm", { token });

export const requestReset = (email: string) => send<null>("POST", "/auth/forgot", { email });

export const resetPassword = (token: string, password: string) =>
  send<null>("POST", "/auth/reset", { token, password });

export const getAccount = (signal: AbortSignal) => get<Account>("/account/", signal);

export const setEmailAlerts = (on: boolean) =>
  send<Account>("PUT", "/account/", { email_alerts: on });

export const changePassword = (current: string, password: string) =>
  send<null>("PUT", "/account/password", { current, new: password });

export const deleteAccount = (password: string) =>
  send<null>("POST", "/account/delete", { password });

export const connectTelegram = () => send<{ url: string }>("POST", "/account/telegram");

export const finishTelegram = () => send<Account>("POST", "/account/telegram/finish");

export const disconnectTelegram = () => send<null>("DELETE", "/account/telegram");

export const testMyAlerts = () => send<Record<string, string>>("POST", "/account/test");

export const getUsers = (signal: AbortSignal) => get<SiteUser[]>("/users/", signal);

export const setBlocked = (userId: number, isBlocked: boolean) =>
  send<null>("PUT", `/users/${userId}`, { is_blocked: isBlocked });

// Backends that are checked

export type Period = "day" | "week" | "month";

export async function getBackends(signal: AbortSignal) {
  const { limit, endpoints } = await get<{ limit: number; endpoints: Backend[] }>(
    "/endpoints/",
    signal,
  );
  return { limit, backends: endpoints, fetchedAt: Date.now() };
}

export async function getBackend(id: number, period: Period, signal: AbortSignal) {
  const backend = await get<BackendDetails>(`/endpoints/${id}?period=${period}`, signal);
  return { backend, period, fetchedAt: Date.now() };
}

export const addBackend = (name: string, url: string) =>
  send<Backend>("POST", "/endpoints/", { name, url });

export const changeBackend = (
  id: number,
  values: { name: string; url: string; is_paused: boolean },
) => send<Backend>("PUT", `/endpoints/${id}`, values);

export const removeBackend = (id: number) => send<null>("DELETE", `/endpoints/${id}`);
