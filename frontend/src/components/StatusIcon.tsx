export type Tone = "good" | "critical" | "waiting" | "action" | "unusual";

const SHAPES: Record<Tone, string> = {
  good: "M6.5 12.5l3.5 3.5 7.5-8",
  critical: "M12 6.5v7M12 17v.5",
  waiting: "M12 7v5l3 2",
  unusual: "M8 16l4-8 4 8",
  action: "M9.5 7.5l7 4.5-7 4.5z",
};

/** Always shown next to words, so meaning never depends on color alone. */
export function StatusIcon({ tone, size = 20 }: { tone: Tone; size?: number }) {
  return (
    <svg
      className={`status-icon ${tone}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="11" />
      <path d={SHAPES[tone]} />
    </svg>
  );
}
