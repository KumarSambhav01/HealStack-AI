"use client";

import { AutomaticSwitch } from "@/components/AutomaticSwitch";
import { Facts } from "@/components/Facts";
import { HealingHistory } from "@/components/HealingHistory";
import { IncidentTable } from "@/components/IncidentTable";
import { Offline } from "@/components/Offline";
import { TestScenarios } from "@/components/TestScenarios";
import { useSystem } from "@/context/SystemContext";
import { usePolling } from "@/hooks/usePolling";
import { span } from "@/lib/format";
import { isActive } from "@/lib/types";
import { getHealingHistory } from "@/services/api";

export default function HealingPage() {
  const { state, failed } = useSystem();
  const history = usePolling(getHealingHistory, 4_000);

  if (!state) {
    return (
      <main>
        <div className="hero">
          <h1>Healing</h1>
        </div>
        {failed && <Offline />}
      </main>
    );
  }

  const { automatic, fixed, not_fixed, average_recovery_seconds } = state.healing;
  const waiting = state.incidents.filter((i) => isActive(i) && i.healing_action);

  return (
    <main>
      <div className="hero">
        <div>
          <h1>Automatic healing is {automatic ? "on" : "off"}</h1>
          <p>
            {automatic
              ? "HealStack fixes problems by itself and checks the result. After three failed attempts it stops and leaves the incident to you."
              : "HealStack finds problems, and you decide when to heal them. Turn this on to let it act by itself."}
          </p>
        </div>
        <AutomaticSwitch on={automatic} />
      </div>

      {failed && <Offline />}

      <Facts
        facts={[
          { label: "Problems fixed", value: String(fixed) },
          { label: "Attempts that didn't help", value: String(not_fixed) },
          {
            label: "Average time to recover",
            value: average_recovery_seconds === null ? "–" : span(average_recovery_seconds * 1000),
            note: "from detected to fixed",
          },
        ]}
      />

      {waiting.length > 0 && (
        <section aria-labelledby="waiting-heading">
          <h2 id="waiting-heading">Needs healing</h2>
          <IncidentTable incidents={waiting} now={state.fetchedAt} />
        </section>
      )}

      <section aria-labelledby="test-heading">
        <h2 id="test-heading">Try it</h2>
        <TestScenarios />
      </section>

      <section aria-labelledby="history-heading">
        <h2 id="history-heading">History</h2>
        {history.data && <HealingHistory actions={history.data} />}
      </section>
    </main>
  );
}
