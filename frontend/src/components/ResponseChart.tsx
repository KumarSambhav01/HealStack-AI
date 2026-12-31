"use client";

import { useEffect, useRef, useState } from "react";
import { clock, dateTime, toMs } from "@/lib/format";
import type { ResponsePoint } from "@/lib/types";

const HEIGHT = 180;
const TOP = 10;
const BOTTOM = HEIGHT - 28;
const LEFT = 62;
const RIGHT = 12;

/** A round number just above the highest value. */
function roundUp(value: number) {
  const size = 10 ** Math.floor(Math.log10(value));
  return ([1, 2, 5, 10].find((n) => n * size >= value) ?? 10) * size;
}

const inUnits = (ms: number) => (ms >= 1000 ? `${+(ms / 1000).toFixed(1)} s` : `${ms} ms`);

/** How long answers took. Red stretches had failed checks. */
export function ResponseChart({ points, hours, end }: {
  points: ResponsePoint[];
  hours: number;
  end: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [hoverMs, setHoverMs] = useState<number | null>(null);

  useEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  const start = end - hours * 3_600_000;
  const slot = (end - start) / 144;
  const data = points.map((p) => ({ ...p, ms: Math.min(Math.max(toMs(p.time), start), end) }));
  const top = roundUp(Math.max(100, ...data.map((p) => p.response_ms ?? 0)));
  const right = width - RIGHT;
  const x = (ms: number) => LEFT + ((ms - start) / (end - start)) * (right - LEFT);
  const y = (value: number) => BOTTOM - (value / top) * (BOTTOM - TOP);

  // A new line begins after failures and after longer silences.
  const runs: { ms: number; value: number }[][] = [];
  let previous = -Infinity;
  for (const point of data) {
    if (point.response_ms === null) continue;
    if (point.ms - previous > 2.5 * slot) runs.push([]);
    runs[runs.length - 1].push({ ms: point.ms, value: point.response_ms });
    previous = point.ms;
  }

  const hovered =
    hoverMs === null || data.length === 0
      ? null
      : data.reduce((best, p) =>
          Math.abs(p.ms - hoverMs) < Math.abs(best.ms - hoverMs) ? p : best,
        );

  function onPointer(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - rect.left - LEFT) / (right - LEFT);
    setHoverMs(start + share * (end - start));
  }

  function onKeyDown(event: React.KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step || data.length === 0) return;
    event.preventDefault();
    const from = hovered ? data.indexOf(hovered) : data.length;
    setHoverMs(data[Math.min(Math.max(from + step, 0), data.length - 1)].ms);
  }

  const ticks = [0, 1, 2, 3, 4].filter((i) => width >= 480 || i % 2 === 0);
  const label = (ms: number) =>
    hours <= 24 ? clock(ms) : new Date(ms).toLocaleDateString([], { day: "numeric", month: "short" });

  return (
    <div className="panel monitor">
      <div
        ref={box}
        className="response-plot"
        tabIndex={0}
        role="group"
        aria-label="Answer times. Use the arrow keys to read single values."
        onKeyDown={onKeyDown}
        onPointerLeave={() => setHoverMs(null)}
        onBlur={() => setHoverMs(null)}
      >
        {width > 0 && (
          <svg width={width} height={HEIGHT} aria-hidden="true" onPointerMove={onPointer} onPointerDown={onPointer}>
            {data.filter((p) => p.failures > 0).map((p) => {
              const from = Math.max(x(p.ms - slot / 2), LEFT);
              return (
                <rect
                  key={p.time}
                  className="incident-band"
                  x={from}
                  width={Math.max(Math.min(x(p.ms + slot / 2), right) - from, 3)}
                  y={TOP}
                  height={BOTTOM - TOP}
                />
              );
            })}
            {[0, top / 2, top].map((value) => (
              <g key={value}>
                <line className={value ? "grid" : "baseline"} x1={LEFT} x2={right} y1={y(value)} y2={y(value)} />
                <text className="tick" x={LEFT - 8} y={y(value)} dy="0.35em" textAnchor="end">
                  {inUnits(value)}
                </text>
              </g>
            ))}
            {runs.map((run) =>
              run.length === 1 ? (
                <circle key={run[0].ms} className="dot" cx={x(run[0].ms)} cy={y(run[0].value)} r={4} />
              ) : (
                <path
                  key={run[0].ms}
                  className="line"
                  d={run.map((p, i) => `${i ? "L" : "M"}${x(p.ms).toFixed(1)} ${y(p.value).toFixed(1)}`).join("")}
                />
              ),
            )}
            {hovered && (
              <>
                <line className="crosshair" x1={x(hovered.ms)} x2={x(hovered.ms)} y1={TOP} y2={BOTTOM} />
                {hovered.response_ms !== null && (
                  <circle className="dot" cx={x(hovered.ms)} cy={y(hovered.response_ms)} r={4.5} />
                )}
              </>
            )}
            {ticks.map((i) => {
              const ms = start + ((end - start) * i) / 4;
              return (
                <text
                  key={i}
                  className="tick"
                  x={x(ms)}
                  y={BOTTOM + 20}
                  textAnchor={i === 0 ? "start" : i === 4 ? "end" : "middle"}
                >
                  {i === 4 ? "Now" : label(ms)}
                </text>
              );
            })}
          </svg>
        )}
      </div>
      <p className="monitor-caption" role="status">
        {hovered
          ? [
              dateTime(hovered.ms),
              hovered.response_ms === null ? "no good answer" : `answered in ${inUnits(hovered.response_ms)}`,
              hovered.failures > 0 && `${hovered.failures} failed check${hovered.failures > 1 ? "s" : ""}`,
            ].filter(Boolean).join(", ")
          : "Time until your backend answered. Red areas had failed checks. Point at the chart to read values."}
      </p>
    </div>
  );
}
