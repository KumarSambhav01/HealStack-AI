import type { Tone } from "@/components/StatusIcon";
import { duration, toMs } from "./format";
import type { Backend } from "./types";

/** The state of a backend in words, the same on every page. */
export function describeBackend(backend: Backend, now: number): { tone: Tone; title: string; note: string } {
  const { last_check: last, outage } = backend;

  if (backend.is_paused) {
    return { tone: "waiting", title: "Paused", note: "It is not checked, and you get no alerts." };
  }
  if (outage) {
    return {
      tone: "critical",
      title: `Down for ${duration(now - toMs(outage.started_at))}`,
      note: outage.cause,
    };
  }
  if (!last || backend.state === "WAITING") {
    return { tone: "waiting", title: "Waiting for the next check", note: "This takes a few seconds." };
  }
  if (last.cause) {
    return { tone: "unusual", title: "The last check failed", note: `${last.cause}. Checking again.` };
  }
  return { tone: "good", title: "Works", note: `Answered in ${last.response_ms} ms` };
}

/** 100% only if really nothing failed. */
export const uptimeText = (uptime: { percent: number } | null) =>
  uptime === null
    ? "No checks yet"
    : uptime.percent === 100
      ? "100%"
      : `${(Math.floor(uptime.percent * 100) / 100).toFixed(2)}%`;
