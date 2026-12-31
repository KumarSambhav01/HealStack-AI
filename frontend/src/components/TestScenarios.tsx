"use client";

import { useState } from "react";
import { useSystem } from "@/context/SystemContext";
import { startScenario } from "@/services/api";

const SCENARIOS = [
  {
    name: "cpu",
    title: "Keep the CPU busy",
    detail:
      "Uses every core for 90 seconds at the lowest priority. HealStack notices within a minute and finds out which program it is.",
    button: "Start CPU test",
  },
  {
    name: "container",
    title: "Crash a container",
    detail:
      "Kills the demo web server in Docker. HealStack notices within about 10 seconds, restarts it and checks its health.",
    button: "Crash container",
  },
  {
    name: "temp-files",
    title: "Fill the temporary folder",
    detail:
      "Writes about 55 MB of empty files to runtime/temp. HealStack deletes them and measures the folder again.",
    button: "Fill folder",
  },
  {
    name: "monitoring",
    title: "Pause monitoring",
    detail:
      "Stops new readings. HealStack notices after 3 to 4 minutes, restarts the loop and waits for a new reading.",
    button: "Pause monitoring",
  },
];

export function TestScenarios() {
  const { refresh } = useSystem();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ name: string; text: string } | null>(null);

  async function start(name: string) {
    setBusy(true);
    setMessage(null);
    try {
      setMessage({ name, text: await startScenario(name) });
      refresh();
    } catch (error) {
      setMessage({ name, text: error instanceof Error ? error.message : String(error) });
    }
    setBusy(false);
  }

  return (
    <ul className="scenarios">
      {SCENARIOS.map((scenario) => (
        <li key={scenario.name} className="panel">
          <h3>{scenario.title}</h3>
          <p>{scenario.detail}</p>
          <p className="scenario-message" role="status">
            {message?.name === scenario.name && message.text}
          </p>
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
