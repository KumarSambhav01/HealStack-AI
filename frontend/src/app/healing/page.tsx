"use client";

import { HealingHistory } from "@/components/HealingHistory";
import { TestScenarios } from "@/components/TestScenarios";
import { usePolling } from "@/hooks/usePolling";
import { API_URL, getHealingHistory } from "@/services/api";

export default function HealingPage() {
  const history = usePolling(getHealingHistory, 10_000);

  return (
    <main>
      <h1 className="page-title">Healing</h1>

      <section aria-labelledby="history-heading">
        <div className="section-head">
          <h2 id="history-heading">History</h2>
        </div>
        {history.error && (
          <p className="empty">
            Can&apos;t load the history from {API_URL}. Check that the backend is
            running.
          </p>
        )}
        {history.data && <HealingHistory actions={history.data} />}
      </section>

      <section aria-labelledby="test-heading">
        <div className="section-head">
          <h2 id="test-heading">Test healing</h2>
        </div>
        <p className="empty">
          Each test causes a controlled problem and opens an incident on the
          dashboard, where you can heal it.
        </p>
        <TestScenarios />
      </section>
    </main>
  );
}
