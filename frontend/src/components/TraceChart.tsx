import { clock, percent, toMs } from "@/lib/format";
import type { Incident } from "@/lib/types";

interface Point {
  ms: number;
  value: number;
}

interface Props {
  name: string;
  width: number;
  start: number;
  end: number;
  limit: number;
  points: Point[];
  hovered: Point | null;
  /** Readings that anomaly detection found unusual. */
  anomalies: Point[];
  incidents: Incident[];
  showAxis: boolean;
  onHover: (ms: number) => void;
}

const PLOT_HEIGHT = 104;
const TOP = 8;
const AXIS = 26;
const LEFT = 40;
const RIGHT = 10;

// Readings arrive every minute. A longer silence is a gap, not a line.
const GAP_MS = 3 * 60_000;

export function TraceChart(props: Props) {
  const { name, width, start, end, limit, points, hovered, showAxis } = props;
  const bottom = TOP + PLOT_HEIGHT;
  const height = bottom + (showAxis ? AXIS : 8);
  const right = width - RIGHT;

  const x = (ms: number) => LEFT + ((ms - start) / (end - start)) * (right - LEFT);
  const y = (value: number) => bottom - (value / 100) * PLOT_HEIGHT;

  const runs: Point[][] = [];
  points.forEach((point, i) => {
    const isNewRun = i === 0 || point.ms - points[i - 1].ms > GAP_MS;
    if (isNewRun) runs.push([]);
    runs[runs.length - 1].push(point);
  });
  const line = (run: Point[]) =>
    run.map((p, i) => `${i ? "L" : "M"}${x(p.ms).toFixed(1)} ${y(p.value).toFixed(1)}`).join("");

  const tickCount = width < 480 ? 2 : 4;
  const ticks = Array.from(
    { length: tickCount + 1 },
    (_, i) => start + ((end - start) * i) / tickCount,
  );

  const last = points.at(-1);
  const marker = hovered ?? last;
  const labelOnLeft = hovered !== null && x(hovered.ms) > right - 64;

  function onPointerMove(event: React.PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left - LEFT) / (right - LEFT);
    props.onHover(start + Math.min(Math.max(share, 0), 1) * (end - start));
  }

  return (
    <svg
      width={width}
      height={height}
      role="img"
      aria-label={`${name} usage over time${last ? `, latest saved value ${percent(last.value)}` : ""}`}
      onPointerMove={onPointerMove}
      onPointerDown={onPointerMove}
    >
      {[0, 50, 100].map((value) => (
        <g key={value}>
          <line className={value ? "grid" : "baseline"} x1={LEFT} x2={right} y1={y(value)} y2={y(value)} />
          <text className="tick" x={LEFT - 8} y={y(value)} dy="0.35em" textAnchor="end">
            {value}%
          </text>
        </g>
      ))}

      {props.incidents.map((incident) => {
        const from = Math.max(toMs(incident.created_at), start);
        const to = incident.resolved_at
          ? toMs(incident.resolved_at)
          : incident.status === "OPEN" || incident.status === "HEALING"
            ? end
            : toMs(incident.updated_at);
        if (to <= from) return null;
        return (
          <rect
            key={incident.id}
            className="incident-band"
            x={x(from)}
            width={Math.max(x(Math.min(to, end)) - x(from), 2)}
            y={TOP}
            height={PLOT_HEIGHT}
          />
        );
      })}

      <line className="limit" x1={LEFT} x2={right} y1={y(limit)} y2={y(limit)} />

      {runs.map((run) => (
        <g key={run[0].ms}>
          <path
            className="area"
            d={`${line(run)}L${x(run[run.length - 1].ms)} ${bottom}L${x(run[0].ms)} ${bottom}Z`}
          />
          <path className="line" d={line(run)} />
        </g>
      ))}

      {hovered && (
        <line className="crosshair" x1={x(hovered.ms)} x2={x(hovered.ms)} y1={TOP} y2={bottom} />
      )}
      {marker && <circle className="dot" cx={x(marker.ms)} cy={y(marker.value)} r={4.5} />}
      {/* On top of the dot, which would hide the newest one. */}
      {props.anomalies.map((point) => (
        <path
          key={point.ms}
          className="anomaly"
          d={`M${x(point.ms)} ${y(point.value) - 7}l7 7l-7 7l-7 -7Z`}
        />
      ))}
      {hovered && (
        <text
          className="hover-value"
          x={x(hovered.ms) + (labelOnLeft ? -10 : 10)}
          y={Math.min(Math.max(y(hovered.value) - 8, TOP + 14), bottom - 6)}
          textAnchor={labelOnLeft ? "end" : "start"}
        >
          {percent(hovered.value)}
        </text>
      )}

      {showAxis &&
        ticks.map((ms, i) => (
          <text
            key={i}
            className="tick"
            x={x(ms)}
            y={bottom + 20}
            textAnchor={i === 0 ? "start" : i === tickCount ? "end" : "middle"}
          >
            {i === tickCount ? "Now" : clock(ms)}
          </text>
        ))}
    </svg>
  );
}
