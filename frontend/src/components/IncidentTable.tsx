"use client";

import Link from "next/link";
import { useState } from "react";
import { useSystem } from "@/context/SystemContext";
import { dateTime, duration, toMs, onComputer } from "@/lib/format";
import { isActive, STATUS_NAMES, type Incident } from "@/lib/types";
import { HealControls } from "./HealControls";
import { StatusIcon } from "./StatusIcon";

const FIRST_ROWS = 8;

interface Props {
  incidents: Incident[];
  now: number;
}

export function IncidentTable({ incidents, now }: Props) {
  const { state, refresh } = useSystem();
  // With one computer its name would only be noise.
  const showComputer = (state?.computers.length ?? 1) > 1;
  const [message, setMessage] = useState("");
  const [showAll, setShowAll] = useState(false);

  if (incidents.length === 0) {
    return (
      <p className="panel empty">
        No incidents yet. One opens here when usage goes above its limit.
      </p>
    );
  }

  // Active first; the backend already sends newest first.
  const sorted = [...incidents.filter(isActive), ...incidents.filter((i) => !isActive(i))];
  const visible = showAll ? sorted : sorted.slice(0, FIRST_ROWS);

  return (
    <>
      <p className="result-message" role="status">{message}</p>
      <div className="panel table-scroll">
        <table className="stacking">
          <thead>
            <tr>
              <th scope="col">Status</th>
              <th scope="col">Incident</th>
              <th scope="col">Opened</th>
              <th scope="col">Lasted</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((incident) => {
              const active = isActive(incident);
              const opened = toMs(incident.created_at);
              const ended = incident.resolved_at ? toMs(incident.resolved_at) : active ? now : null;
              return (
                <tr key={incident.id} className={active ? "active" : undefined}>
                  <td>
                    <span className="status">
                      <StatusIcon tone={active ? "critical" : "good"} size={18} />
                      {STATUS_NAMES[incident.status] ?? incident.status}
                    </span>
                  </td>
                  <td>
                    <Link href={`/incidents/${incident.id}`} className="incident-link">
                      {incident.title}
                    </Link>
                    {showComputer && <p>{onComputer(incident)}</p>}
                    {incident.description && <p>{incident.description}</p>}
                    {incident.root_cause && (
                      <p>Likely cause: {incident.root_cause.cause}.</p>
                    )}
                    {active && (
                      <HealControls
                        incident={incident}
                        onChanged={refresh}
                        onMessage={setMessage}
                      />
                    )}
                  </td>
                  <td className="nowrap">{dateTime(opened)}</td>
                  <td>
                    {ended === null
                      ? "Not recorded"
                      : `${duration(ended - opened)}${active ? " so far" : ""}`}
                    {incident.includes_downtime && <p>Includes time HealStack was off</p>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {sorted.length > FIRST_ROWS && (
        <button type="button" className="show-more" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Show fewer incidents" : `Show all ${sorted.length} incidents`}
        </button>
      )}
    </>
  );
}
