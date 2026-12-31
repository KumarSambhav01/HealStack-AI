"use client";

import Link from "next/link";
import { useState } from "react";
import { usePolling } from "@/hooks/usePolling";
import type { Incident } from "@/lib/types";
import { getSettings, writeSummary } from "@/services/api";

/** A few sentences about the incident, written by a language model. */
export function Summary({ incident, onChanged }: { incident: Incident; onChanged: () => void }) {
  const settings = usePolling(getSettings, 60_000);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { summary } = incident;

  async function write() {
    setBusy(true);
    setError("");
    try {
      await writeSummary(incident.id);
      onChanged();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
    setBusy(false);
  }

  if (!settings.data) return null;

  return (
    <section aria-labelledby="summary-heading">
      <h2 id="summary-heading">Summary</h2>
      <div className="panel summary">
        {summary && (
          <>
            <p className="summary-text">{summary.text}</p>
            <p>
              Written by the AI model {summary.model} from the facts below. It can
              contain mistakes.
            </p>
          </>
        )}
        {settings.data.ai_model ? (
          <button type="button" className="secondary" disabled={busy} onClick={write}>
            {busy ? "Writing, this can take a minute…" : summary ? "Write it again" : "Write a summary with AI"}
          </button>
        ) : (
          !summary && (
            <p>
              An AI model can describe this incident in a few sentences.{" "}
              <Link href="/settings">See how to set one up</Link>
            </p>
          )
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
      </div>
    </section>
  );
}
