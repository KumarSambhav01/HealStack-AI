/**
 * The backend saves metric times in UTC but without a time zone marker.
 * JavaScript would read those as local time, so add the marker.
 */
export function toMs(value: string): number {
  const hasZone = /(Z|[+-]\d\d:\d\d)$/.test(value);
  return Date.parse(hasZone ? value : `${value}Z`);
}

export const percent = (value: number) => `${value.toFixed(1)}%`;

export const clock = (ms: number) =>
  new Date(ms).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

export const clockWithSeconds = (ms: number) =>
  new Date(ms).toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  });

/** Like duration, but exact below a minute: "8 s". */
export const span = (ms: number) =>
  ms < 59_500 ? `${Math.max(Math.round(ms / 1000), 1)} s` : duration(ms);

export const dateTime = (ms: number) =>
  new Date(ms).toLocaleString([], {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });

export function duration(ms: number): string {
  const minutes = Math.round(ms / 60_000);
  if (minutes < 1) return "under 1 min";
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "1 day" : `${days} days`;
}

/** Where an incident happened, as a line of its own. */
export const onComputer = (incident: { computer_id: number; computer_name: string }) =>
  incident.computer_id === 1 ? "On this computer" : `On ${incident.computer_name}`;
