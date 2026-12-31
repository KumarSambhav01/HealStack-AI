"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useState } from "react";
import { HealControls } from "@/components/HealControls";
import { Offline } from "@/components/Offline";
import { StatusIcon } from "@/components/StatusIcon";
import { Summary } from "@/components/Summary";
import { Timeline } from "@/components/Timeline";
import { useSystem } from "@/context/SystemContext";
import { usePolling } from "@/hooks/usePolling";
import { dateTime, span, toMs, onComputer } from "@/lib/format";
import { isActive, STATUS_NAMES, type Confidence, type Incident } from "@/lib/types";
import { getTimeline } from "@/services/api";

const CONFIDENCE: Record<Confidence, string> = {
  HIGH: "The evidence points clearly to this.",
  MEDIUM: "This is likely, but the evidence allows other causes.",
  LOW: "There was little evidence, so treat this as a hint.",
};

function summary(incident: Incident, now: number) {
  const opened = toMs(incident.created_at);
  const status = STATUS_NAMES[incident.status] ?? incident.status;
  if (isActive(incident))
    return `${status} for ${span(now - opened)}, since ${dateTime(opened)}.`;
  if (!incident.resolved_at) return `${status}. Opened ${dateTime(opened)}.`;
  const lasted = span(toMs(incident.resolved_at) - opened);
  const note = incident.includes_downtime ? " That includes time HealStack was off." : "";
  return `${status} after ${lasted}. Opened ${dateTime(opened)}.${note}`;
}

export default function IncidentPage() {
  const id = Number(useParams<{ id: string }>().id);
  const { state, failed, refresh } = useSystem();
  const [message, setMessage] = useState("");
  const load = useCallback((signal: AbortSignal) => getTimeline(id, signal), [id]);
  const timeline = usePolling(load, 4_000);

  const incident = state?.incidents.find((i) => i.id === id);

  if (!incident) {
    return (
      <main>
        <div className="hero">
          <h1>{state ? "This incident doesn't exist" : "Incident"}</h1>
        </div>
        {failed ? <Offline /> : state && <Link href="/server">Go to the dashboard</Link>}
      </main>
    );
  }

  const cause = incident.root_cause;

  return (
    <main>
      <div className="banner">
        <StatusIcon tone={isActive(incident) ? "critical" : "good"} size={44} />
        <div>
          <h1>{incident.title}</h1>
          <p>{summary(incident, state!.fetchedAt)}</p>
          {state!.computers.length > 1 && <p>{onComputer(incident)}</p>}
          <p>{incident.description}</p>
          {isActive(incident) && (
            <HealControls
              incident={incident}
              onMessage={setMessage}
              onChanged={() => {
                refresh();
                timeline.refresh();
              }}
            />
          )}
        </div>
      </div>
      <p className="result-message" role="status">{message}</p>

      <Summary incident={incident} onChanged={refresh} />

      <div className="incident-columns">
        <section aria-labelledby="cause-heading">
          <h2 id="cause-heading">Likely cause</h2>
          <div className="panel cause">
            {cause ? (
              <>
                <p className="cause-text">{cause.cause}.</p>
                <p>{CONFIDENCE[cause.confidence]}</p>
                {cause.evidence.length > 0 && (
                  <>
                    <h3>What HealStack saw</h3>
                    <ul>
                      {cause.evidence.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </>
                )}
              </>
            ) : (
              <p>
                No cause was recorded. HealStack looks for one when it opens an
                incident itself, not for incidents created by hand or before
                this feature existed.
              </p>
            )}
          </div>
        </section>

        <section aria-labelledby="timeline-heading">
          <h2 id="timeline-heading">What happened</h2>
          {timeline.data && <Timeline events={timeline.data} />}
        </section>
      </div>
    </main>
  );
}
