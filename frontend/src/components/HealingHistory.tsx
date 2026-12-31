import Link from "next/link";
import { clockWithSeconds, dateTime, span, toMs } from "@/lib/format";
import { ACTION_NAMES, outcome } from "@/lib/healing";
import type { HealingAction } from "@/lib/types";
import { StatusIcon, type Tone } from "./StatusIcon";

interface Step {
  tone: Tone;
  label: string;
  ms: number | null;
}

function steps(action: HealingAction): Step[] {
  const { tone, label } = outcome(action);
  const automatic = action.triggered_by === "AUTOMATIC";
  return [
    { tone: "critical", label: "Detected", ms: toMs(action.detected_at) },
    {
      tone: "action",
      label: automatic ? "Healing started automatically" : "Healing started by you",
      ms: action.started_at ? toMs(action.started_at) : null,
    },
    { tone, label, ms: action.completed_at ? toMs(action.completed_at) : null },
  ];
}

/** Each attempt drawn as what happened, in order: detected, healed, checked. */
export function HealingHistory({ actions }: { actions: HealingAction[] }) {
  if (actions.length === 0) {
    return (
      <p className="panel empty">
        Nothing has been healed yet. Start a test above to see the first entry.
      </p>
    );
  }

  return (
    <ol className="panel history">
      {actions.map((action) => {
        const track = steps(action);
        const total =
          action.completed_at && toMs(action.completed_at) - toMs(action.detected_at);
        return (
          <li key={action.id}>
            <div className="history-head">
              <div>
                <h3>{ACTION_NAMES[action.action_type] ?? action.action_type}</h3>
                <p>
                  <Link href={`/incidents/${action.incident_id}`}>{action.incident_title}</Link>
                </p>
              </div>
              <p className="history-when">
                {dateTime(toMs(action.created_at))}
                {total !== null && <strong>{span(Number(total))} in total</strong>}
              </p>
            </div>
            <ol className="track">
              {track.map((step) => (
                <li key={step.label}>
                  <StatusIcon tone={step.tone} size={20} />
                  <span>
                    {step.label}
                    <time>{step.ms ? clockWithSeconds(step.ms) : "Not yet"}</time>
                  </span>
                </li>
              ))}
            </ol>
            <p className="history-log">
              {[action.logs.replaceAll("\n", " "), action.error_message]
                .filter(Boolean)
                .join(" ")}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
