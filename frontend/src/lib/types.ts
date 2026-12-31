export type MetricKey = "cpu_usage" | "memory_usage" | "disk_usage";

export type Usage = Record<MetricKey, number>;

export interface Reading extends Usage {
  id: number;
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
