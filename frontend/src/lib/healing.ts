import type { Tone } from "@/components/StatusIcon";
import type { HealingAction } from "./types";

export const ACTION_NAMES: Record<string, string> = {
  clear_temp_files: "Clear temporary files",
  restart_monitor: "Restart monitoring",
  restart_service: "Restart service",
  restart_container: "Restart container",
};

/** One plain phrase for the two status fields of a healing attempt. */
export function outcome(action: HealingAction): { tone: Tone; label: string } {
  if (action.status === "PENDING" || action.status === "RUNNING")
    return { tone: "waiting", label: "Running" };
  if (action.status === "FAILED") return { tone: "critical", label: "Failed" };
  if (action.is_simulated) return { tone: "waiting", label: "Simulated" };
  return action.verification_status === "RECOVERED"
    ? { tone: "good", label: "Fixed" }
    : { tone: "critical", label: "Still broken" };
}
