"use client";

import { useCallback, useState } from "react";
import { IncidentTable } from "@/components/IncidentTable";
import { ReadingsTable } from "@/components/ReadingsTable";
import { StatusBanner } from "@/components/StatusBanner";
import { VitalsMonitor } from "@/components/VitalsMonitor";
import { usePolling } from "@/hooks/usePolling";
import { getLiveUsage, getOverview } from "@/services/api";

const RANGES = [
  { minutes: 60, label: "1 hour" },
  { minutes: 360, label: "6 hours" },
  { minutes: 1440, label: "24 hours" },
];

export default function DashboardPage() {
  const [minutes, setMinutes] = useState(60);
  const loadOverview = useCallback(
    (signal: AbortSignal) => getOverview(minutes, signal),
    [minutes],
  );
  const overview = usePolling(loadOverview, 10_000);
  const live = usePolling(getLiveUsage, 4_000);

  return (
    <div className="page">
      <header className="masthead">
        <span className="wordmark">HealStack AI</span>
      </header>

      <main>
        <StatusBanner overview={overview.data} failed={overview.error !== null} />

        {overview.data && (
          <>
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
                overview={overview.data}
                live={live.error ? null : live.data}
                minutes={minutes}
              />
              <ReadingsTable readings={overview.data.readings} />
            </section>

            <section aria-labelledby="incidents-heading">
              <div className="section-head">
                <h2 id="incidents-heading">Incidents</h2>
              </div>
              <IncidentTable
                incidents={overview.data.incidents}
                now={overview.data.fetchedAt}
              />
            </section>
          </>
        )}
      </main>
    </div>
  );
}
