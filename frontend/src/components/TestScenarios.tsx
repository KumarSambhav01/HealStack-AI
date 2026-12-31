"use client";

import { useState } from "react";
import { startScenario } from "@/services/api";

const SCENARIOS = [
  {
    name: "temp-files",
    title: "Fill the temporary folder",
    detail:
      "Writes about 55 MB of empty files to runtime/temp. Healing deletes them and measures the folder again.",
    button: "Fill folder",
  },
  {
    name: "monitoring",
    title: "Pause monitoring",
    detail:
      "Stops new readings. After 3 to 4 minutes HealStack notices by itself. Healing restarts the loop and waits for a new reading.",
    button: "Pause monitoring",
  },
  {
    name: "service",
    title: "Fail a pretend service",
    detail:
      "Healing is only simulated here, so the incident stays open until you close it.",
    button: "Fail service",
  },
];

export function TestScenarios() {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ name: string; text: string } | null>(null);

  async function start(name: string) {
    setBusy(true);
    setMessage(null);
    try {
      setMessage({ name, text: await startScenario(name) });
    } catch (error) {
      setMessage({ name, text: error instanceof Error ? error.message : String(error) });
    }
    setBusy(false);
  }

  return (
    <ul className="scenarios">
      {SCENARIOS.map((scenario) => (
        <li key={scenario.name}>
          <div>
            <h3>{scenario.title}</h3>
            <p>{scenario.detail}</p>
            <p className="scenario-message" role="status">
              {message?.name === scenario.name && message.text}
            </p>
          </div>
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => start(scenario.name)}
          >
            {scenario.button}
          </button>
        </li>
      ))}
    </ul>
  );
}
