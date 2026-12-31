"use client";

import { useState } from "react";
import { useSystem } from "@/context/SystemContext";
import { setAutomaticHealing } from "@/services/api";

export function AutomaticSwitch({ on }: { on: boolean }) {
  const { refresh } = useSystem();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function toggle() {
    setBusy(true);
    setError("");
    try {
      await setAutomaticHealing(!on);
      refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
    setBusy(false);
  }

  return (
    <div className="switch-area">
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label="Automatic healing"
        className="switch"
        disabled={busy}
        onClick={toggle}
      >
        <span className="switch-knob" />
      </button>
      <p role="alert">{error}</p>
    </div>
  );
}
