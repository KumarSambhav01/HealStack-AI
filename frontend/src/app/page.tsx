"use client";

import { useCallback, useState } from "react";
import { Facts } from "@/components/Facts";
import { IncidentTable } from "@/components/IncidentTable";
import { ReadingsTable } from "@/components/ReadingsTable";
import { StatusBanner } from "@/components/StatusBanner";
import { VitalsMonitor } from "@/components/VitalsMonitor";
import { useSystem } from "@/context/SystemContext";
import { usePolling } from "@/hooks/usePolling";
import { getLiveUsage, getUsageHistory } from "@/services/api";

const RANGES = [
  { minutes: 60, label: "1 hour" },
  { minutes: 360, label: "6 hours" },
  { minutes: 1440, label: "24 hours" },
];

export default function DashboardPage() {
  const { state, failed, containers } = useSystem();
  const [minutes, setMinutes] = useState(60);
  const loadUsage = useCallback(
    (signal: AbortSignal) => getUsageHistory(minutes, signal),
    [minutes],
  );
  const usage = usePolling(loadUsage, 10_000);
  const live = usePolling(getLiveUsage, 3_000);

  const working = containers?.managed.filter((c) => c.is_working).length;

  return (
    <main>
      <StatusBanner state={state} usage={usage.data} failed={failed} />

      {state && usage.data && (
        <>
          <Facts
            facts={[
              {
                label: "Containers working",
                value: containers?.docker_available
                  ? `${working} of ${containers.managed.length}`
                  : "–",
                note: containers && !containers.docker_available ? "Docker isn't answering" : undefined,
              },
              { label: "Problems fixed", value: String(state.healing.fixed) },
              { label: "Automatic healing", value: state.healing.automatic ? "On" : "Off" },
            ]}
          />

          <section aria-labelledby="usage-heading">
            <div className="section-head">
              <h2 id="usage-heading">Usage</h2>
              <div className="ranges" role="group" aria-label="Time range">
                {RANGES.map((range) => (
                  <button
                    key={range.minutes}
                    type="button"
                    aria-pressed={range.minutes === minutes}
                    onClick={() => setMinutes(range.minutes)}
                  >
                    {range.label}
                  </button>
                ))}
              </div>
            </div>
            <VitalsMonitor
              usage={usage.data}
              incidents={state.incidents}
              live={live.error ? null : live.data}
              minutes={minutes}
            />
            <ReadingsTable readings={usage.data.readings} />
          </section>

          <section aria-labelledby="incidents-heading">
            <h2 id="incidents-heading">Incidents</h2>
            <IncidentTable incidents={state.incidents} now={state.fetchedAt} />
          </section>
        </>
      )}
    </main>
  );
}
