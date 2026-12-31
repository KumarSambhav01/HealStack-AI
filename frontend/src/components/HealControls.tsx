"use client";

import { useState } from "react";
import { ACTION_NAMES, outcome } from "@/lib/healing";
import type { Incident } from "@/lib/types";
import { closeIncident, runHealing } from "@/services/api";

interface Props {
  incident: Incident;
  onChanged: () => void;
  onMessage: (message: string) => void;
}

/** Buttons for one active incident: heal it, or close it by hand. */
export function HealControls({ incident, onChanged, onMessage }: Props) {
  const [busy, setBusy] = useState<"heal" | "close" | null>(null);

  async function perform(kind: "heal" | "close", work: () => Promise<string>) {
    setBusy(kind);
    onMessage("");
    try {
      onMessage(await work());
    } catch (error) {
      onMessage(error instanceof Error ? error.message : String(error));
    }
    setBusy(null);
    onChanged();
  }

  if (incident.status === "HEALING" || busy === "heal") {
    return <p className="healing-now">Healing and checking the result…</p>;
  }

  const action = incident.healing_action;

  return (
    <div className="controls">
      {action && (
        <button
          type="button"
          className="primary"
          disabled={busy !== null}
          title={ACTION_NAMES[action]}
          onClick={() =>
            perform("heal", async () => {
              const result = await runHealing(incident.id, action);
              return [
                `${incident.title}: ${outcome(result).label.toLowerCase()}.`,
                result.logs.replaceAll("\n", " "),
                result.error_message,
              ].filter(Boolean).join(" ");
            })
          }
        >
          Heal
        </button>
      )}
      <button
        type="button"
        className="secondary"
        disabled={busy !== null}
        onClick={() =>
          perform("close", async () => {
            await closeIncident(incident.id);
            return `${incident.title}: closed.`;
          })
        }
      >
        Close
      </button>
    </div>
  );
}
