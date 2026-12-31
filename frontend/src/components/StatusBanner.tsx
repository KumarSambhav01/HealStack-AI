import { duration, toMs } from "@/lib/format";
import { isActive, METRICS } from "@/lib/types";
import { API_URL, type Overview } from "@/services/api";
import { StatusIcon, type Tone } from "./StatusIcon";

const STALE_AFTER_MS = 3 * 60_000;

interface Status {
  tone: Tone;
  title: string;
  detail: React.ReactNode;
}

function describe(overview: Overview | null, failed: boolean): Status {
  if (failed) {
    return {
      tone: "critical",
      title: "Can't reach the backend",
      detail: (
        <>
          Nothing is answering properly at {API_URL}. Check that Docker is
          running, then start the backend from the project folder:{" "}
          <code>python -m uvicorn backend.app.main:app --reload --reload-dir backend</code>
          {overview && " The readings below are from before the connection was lost."}
        </>
      ),
    };
  }

  if (!overview) {
    return { tone: "waiting", title: "Connecting", detail: "Loading the latest readings." };
  }

  const active = overview.incidents.filter(isActive);
  const { latest, fetchedAt } = overview;
  const age = latest ? fetchedAt - toMs(latest.created_at) : Infinity;

  const stalled = active.some((i) => i.incident_type === "MONITOR_STALLED");

  if (age > STALE_AFTER_MS) {
    return {
      tone: "critical",
      title: "Monitoring has stopped",
      detail: stalled
        ? "No new readings are being saved. Press Heal on the incident below to restart it."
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

  return {
    tone: "critical",
    title: metric ? `${metric.name} usage is too high` : newest.title,
    detail: [
      `Open for ${duration(fetchedAt - toMs(newest.created_at))}.`,
      others > 0 && `${others} other incident${others > 1 ? "s are" : " is"} also open.`,
    ].filter(Boolean).join(" "),
  };
}

export function StatusBanner(props: { overview: Overview | null; failed: boolean }) {
  const status = describe(props.overview, props.failed);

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
