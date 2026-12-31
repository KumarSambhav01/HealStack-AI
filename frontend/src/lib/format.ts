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

export const dateTime = (ms: number) =>
  new Date(ms).toLocaleString([], {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });

export function duration(ms: number): string {
  const minutes = Math.round(ms / 60_000);
  if (minutes < 1) return "less than a minute";
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "1 day" : `${days} days`;
}
