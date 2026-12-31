export type MetricKey = "cpu_usage" | "memory_usage" | "disk_usage";

export type Usage = Record<MetricKey, number>;

export interface Reading extends Usage {
  id: number;
  created_at: string;
}

export interface Computer {
  id: number;
  name: string;
  is_local: boolean;
  is_online: boolean;
  last_seen_at: string | null;
  latest_metric: Reading | null;
}

export interface AlertInfo {
  id: number;
  incident_id: number;
  channel: string;
  subject: string;
  status: "PENDING" | "SENT" | "FAILED";
  error: string | null;
  created_at: string;
}

export type Confidence = "HIGH" | "MEDIUM" | "LOW";

export const STATUS_NAMES: Record<string, string> = {
  OPEN: "Open",
  HEALING: "Healing",
  RESOLVED: "Resolved",
  CLOSED: "Closed",
};

export interface TimelineEvent {
  time: string;
  kind:
    | "ANOMALY"
    | "OPENED"
    | "HEALING_STARTED"
    | "HEALING_FIXED"
    | "HEALING_FAILED"
    | "RESOLVED";
  text: string;
}

export interface Anomaly {
  id: number;
  metric_id: number;
  metric_type: MetricKey;
  metric_value: number;
  typical_value: number;
  anomaly_score: number;
  created_at: string;
}

export interface Incident {
  id: number;
  computer_id: number;
  computer_name: string;
  incident_type: string;
  /** The container name, for container incidents. */
  target: string | null;
  title: string;
  description: string | null;
  severity: string;
  status: string;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  /** Empty for incidents created by hand or before this existed. */
  root_cause: { cause: string; confidence: Confidence; evidence: string[] } | null;
  summary: { text: string; model: string; created_at: string } | null;
  /** The action that may heal this incident, if there is one. */
  healing_action: string | null;
  /** HealStack was off for part of the time, so the duration is uncertain. */
  includes_downtime: boolean;
}

export interface HealingAction {
  id: number;
  incident_id: number;
  incident_title: string;
  action_type: string;
  triggered_by: "MANUAL" | "AUTOMATIC";
  status: "PENDING" | "RUNNING" | "SUCCEEDED" | "FAILED";
  verification_status: "PENDING" | "RECOVERED" | "NOT_RECOVERED" | "SKIPPED";
  is_simulated: boolean;
  logs: string;
  error_message: string | null;
  detected_at: string;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface HealingSummary {
  automatic: boolean;
  fixed: number;
  not_fixed: number;
  average_recovery_seconds: number | null;
}

export interface Container {
  name: string;
  image: string;
  state: string;
  health: string | null;
  /** Why it is down, or null. */
  problem: string | null;
  is_working: boolean;
  since: string;
}

export interface ContainerList {
  docker_available: boolean;
  managed: Container[];
  other_count: number;
}

export interface Dashboard {
  latest_metric: Reading | null;
  thresholds: Usage;
}

export const METRICS: { key: MetricKey; type: string; name: string }[] = [
  { key: "cpu_usage", type: "CPU", name: "CPU" },
  { key: "memory_usage", type: "MEMORY", name: "Memory" },
  { key: "disk_usage", type: "DISK", name: "Disk" },
];

export const isActive = (incident: Incident) =>
  incident.status === "OPEN" || incident.status === "HEALING";

// People and the backends they have checked

export interface User {
  username: string;
  is_admin: boolean;
  /** False when HealStack runs at a hosting service, not on an own server. */
  monitors_server: boolean;
}

export interface SiteOptions {
  sign_up_open: boolean;
  contact_email: string;
  backends_per_user: number;
}

export interface Account {
  username: string;
  is_admin: boolean;
  email_alerts: boolean;
  email_available: boolean;
  telegram_available: boolean;
  /** Where alerts go right now: EMAIL, TELEGRAM */
  channels: Partial<Record<string, string>>;
}

export interface SiteUser {
  username: string;
  is_admin: boolean;
  id: number;
  is_blocked: boolean;
  created_at: string;
  backends: number;
}

export interface Outage {
  id: number;
  started_at: string;
  ended_at: string | null;
  cause: string;
  advice: string;
  evidence: string | null;
}

interface Uptime {
  percent: number;
  response_ms: number | null;
}

export interface Backend {
  id: number;
  name: string;
  url: string;
  is_paused: boolean;
  state: "WAITING" | "UP" | "DOWN";
  created_at: string;
  last_check: {
    checked_at: string;
    status_code: number | null;
    response_ms: number | null;
    cause: string | null;
  } | null;
  outage: Outage | null;
  day: Uptime | null;
}

export interface ResponsePoint {
  time: string;
  response_ms: number | null;
  failures: number;
}

export interface BackendDetails extends Backend {
  week: Uptime | null;
  month: Uptime | null;
  history: ResponsePoint[];
  outages: Outage[];
}
