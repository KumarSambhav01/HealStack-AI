"use client";

import { useEffect, useRef, useState } from "react";
import { clock, dateTime, percent, toMs } from "@/lib/format";
import { METRICS, type Incident, type Usage } from "@/lib/types";
import type { UsageHistory } from "@/services/api";
import { StatusIcon } from "./StatusIcon";
import { TraceChart } from "./TraceChart";

interface Props {
  usage: UsageHistory;
  incidents: Incident[];
  live: Usage | null;
  minutes: number;
}

/** CPU, memory and disk on one shared timeline, with one shared crosshair. */
export function VitalsMonitor({ usage, incidents, live, minutes }: Props) {
  const { thresholds, fetchedAt, anomalies } = usage;
  const end = fetchedAt;
  const start = end - minutes * 60_000;

  const readings = usage.readings
    .map((reading) => ({ ...reading, ms: toMs(reading.created_at) }))
    .filter((reading) => reading.ms >= start);

  // Remember the time, not the position, so new data can't shift the crosshair.
  const [hoverMs, setHoverMs] = useState<number | null>(null);
  const hovered =
    hoverMs === null || readings.length === 0
      ? null
      : readings.reduce((best, reading) =>
          Math.abs(reading.ms - hoverMs) < Math.abs(best.ms - hoverMs) ? reading : best,
        );

  const unusual = anomalies.find((a) => a.metric_id === hovered?.id);

  const plot = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!plot.current) return;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.floor(entry.contentRect.width)),
    );
    observer.observe(plot.current);
    return () => observer.disconnect();
  }, []);

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "Escape") return setHoverMs(null);
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step || readings.length === 0) return;
    event.preventDefault();
    const from = hovered ? readings.indexOf(hovered) : readings.length;
    const next = Math.min(Math.max(from + step, 0), readings.length - 1);
    setHoverMs(readings[next].ms);
  }

  return (
    <div
      className="panel monitor"
      role="group"
      tabIndex={0}
      aria-label="Usage charts. Use the left and right arrow keys to read past values."
      onKeyDown={onKeyDown}
      onBlur={() => setHoverMs(null)}
      onPointerLeave={() => setHoverMs(null)}
    >
      {METRICS.map(({ key, type, name }, index) => {
        const value = live?.[key] ?? null;
        const limit = thresholds[key];
        const over = value !== null && value > limit;
        const isLast = index === METRICS.length - 1;

        return (
          <div className="trace" key={key}>
            <div className="trace-label">
              <h3>{name}</h3>
              <p className="trace-value">{value === null ? "–" : percent(value)}</p>
              <p className="trace-note">
                {over && <StatusIcon tone="critical" size={16} />}
                {over ? `Above the ${limit}% limit` : `Limit ${limit}%`}
              </p>
            </div>
            <div className="trace-plot" ref={index === 0 ? plot : undefined}>
              {width > 0 && (
                <TraceChart
                  name={name}
                  width={width}
                  start={start}
                  end={end}
                  limit={limit}
                  points={readings.map((r) => ({ ms: r.ms, value: r[key] }))}
                  hovered={hovered && { ms: hovered.ms, value: hovered[key] }}
                  anomalies={anomalies
                    .filter((a) => a.metric_type === key)
                    .map((a) => ({ ms: toMs(a.created_at), value: a.metric_value }))
                    .filter((a) => a.ms >= start)}
                  incidents={incidents.filter((i) => i.incident_type === type)}
                  showAxis={isLast}
                  onHover={setHoverMs}
                />
              )}
            </div>
          </div>
        );
      })}
      <p className="monitor-caption" aria-live="polite">
        {hovered
          ? `${minutes > 720 ? dateTime(hovered.ms) : clock(hovered.ms)}: ${METRICS.map(
              (m) => `${m.name} ${percent(hovered[m.key])}`,
            ).join(", ")}${unusual ? `. Unusual: ${percent(unusual.typical_value)} is typical` : ""}`
          : readings.length === 0
            ? "No readings in this period yet. A new one is saved every minute."
            : "Large numbers are the newest readings. Dashed lines are the limits, shaded areas are incidents, diamonds are unusual readings, and gaps mean no readings were saved. Point at a chart to read past values."}
      </p>
    </div>
  );
}
