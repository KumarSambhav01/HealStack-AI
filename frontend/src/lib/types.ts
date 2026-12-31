export type MetricKey = "cpu_usage" | "memory_usage" | "disk_usage";

export type Usage = Record<MetricKey, number>;

export interface Reading extends Usage {
  id: number;
  created_at: string;
}

export interface Incident {
  id: number;
  incident_type: string;
  title: string;
  description: string | null;
  severity: string;
  status: string;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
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
