import { clockWithSeconds, dateTime, toMs } from "@/lib/format";
import type { TimelineEvent } from "@/lib/types";
import { StatusIcon, type Tone } from "./StatusIcon";

const TONES: Record<TimelineEvent["kind"], Tone> = {
  ANOMALY: "unusual",
  OPENED: "critical",
  HEALING_STARTED: "action",
  HEALING_FIXED: "good",
  HEALING_FAILED: "critical",
  RESOLVED: "good",
};

export function Timeline({ events }: { events: TimelineEvent[] }) {
  // Seconds matter within one incident, the date only if it spans days.
  const first = toMs(events[0].time);
  const last = toMs(events[events.length - 1].time);
  const format = last - first > 12 * 3_600_000 ? dateTime : clockWithSeconds;

  return (
    <ol className="panel timeline">
      {events.map((event, i) => (
        <li key={i}>
          <StatusIcon tone={TONES[event.kind]} size={20} />
          <time>{format(toMs(event.time))}</time>
          <p>{event.text}</p>
        </li>
      ))}
    </ol>
  );
}
