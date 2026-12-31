import { duration, toMs } from "@/lib/format";
import { isActive, METRICS } from "@/lib/types";
import type { SystemState, UsageHistory } from "@/services/api";
import { StatusIcon, type Tone } from "./StatusIcon";

const STALE_AFTER_MS = 3 * 60_000;

interface Status {
  tone: Tone;
  title: string;
  detail: React.ReactNode;
}

interface Props {
  state: SystemState | null;
  usage: UsageHistory | null;
  failed: boolean;
  /** Only the local computer is read by HealStack itself. */
  isLocal: boolean;
}

function describe({ state, usage, failed, isLocal }: Props): Status {
  if (failed) {
    return {
      tone: "critical",
      title: "Can't reach the backend",
      detail: (
        <>
          Check that Docker is running, then start the backend from the project folder:{" "}
          <code>python -m uvicorn backend.app.main:app --reload --reload-dir backend</code>
          {state && " The readings below are from before the connection was lost."}
        </>
      ),
    };
  }

  if (!state || !usage) {
    return { tone: "waiting", title: "Connecting", detail: "Loading the latest readings." };
  }

  const active = state.incidents.filter(isActive);
  const { latest, fetchedAt } = usage;
  const age = latest ? fetchedAt - toMs(latest.created_at) : Infinity;

  const stalled = active.some((i) => i.incident_type === "MONITOR_STALLED");

  if (isLocal && age > STALE_AFTER_MS) {
    return {
      tone: "critical",
      title: "Monitoring has stopped",
      detail: stalled
        ? state.healing.automatic
          ? "No new readings are being saved. HealStack is about to restart it."
          : "No new readings are being saved. Press Heal on the incident below to restart it."
        : latest
        ? `The last reading was saved ${duration(age)} ago. Look for errors in the backend terminal.`
        : "No readings have been saved yet. The first one should appear within a minute of starting the backend.",
    };
  }

  if (active.length === 0) {
    return {
      tone: "good",
      title: "Everything is within limits",
      detail: "No open incidents.",
    };
  }

  const newest = active[0];
  const metric = METRICS.find((m) => m.type === newest.incident_type);
  const others = active.length - 1;
  const isElsewhere = state.computers.some((c) => c.id === newest.computer_id && !c.is_local);
  const place = isElsewhere ? ` on ${newest.computer_name}` : "";

  return {
    tone: "critical",
    title: metric ? `${metric.name} usage is too high${place}` : newest.title,
    detail: [
      newest.root_cause && `Likely cause: ${newest.root_cause.cause}.`,
      `Open for ${duration(fetchedAt - toMs(newest.created_at))}.`,
      others > 0 && `${others} other incident${others > 1 ? "s are" : " is"} also open.`,
    ].filter(Boolean).join(" "),
  };
}

export function StatusBanner(props: Props) {
  const status = describe(props);

  return (
    <div className="banner" role="status">
      <StatusIcon tone={status.tone} size={44} />
      <div>
        <h1>{status.title}</h1>
        <p>{status.detail}</p>
      </div>
    </div>
  );
}
