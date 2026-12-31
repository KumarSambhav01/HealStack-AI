"use client";

import Link from "next/link";
import { useState } from "react";
import { Offline } from "@/components/Offline";
import { StatusIcon } from "@/components/StatusIcon";
import { useSystem } from "@/context/SystemContext";
import { duration, percent, toMs } from "@/lib/format";
import { METRICS, type Computer } from "@/lib/types";
import { addComputer, removeComputer } from "@/services/api";

function heading(computers: Computer[]) {
  const online = computers.filter((c) => c.is_online).length;
  if (computers.length === 1) return "Watching this computer";
  return online === computers.length
    ? `Watching ${online} computers`
    : `${online} of ${computers.length} computers are online`;
}

export default function ComputersPage() {
  const { state, failed, refresh } = useSystem();
  const [name, setName] = useState("");
  const [added, setAdded] = useState<{ name: string; token: string } | null>(null);
  const [error, setError] = useState("");
  const [confirming, setConfirming] = useState<number | null>(null);

  async function perform(work: () => Promise<void>) {
    setError("");
    try {
      await work();
      refresh();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }

  if (!state) {
    return (
      <main>
        <div className="hero"><h1>Computers</h1></div>
        {failed && <Offline />}
      </main>
    );
  }

  return (
    <main>
      <div className="hero">
        <div>
          <h1>{heading(state.computers)}</h1>
          <p>
            Problems on other computers are detected and explained here, but
            never healed. Their agents only send readings.
          </p>
        </div>
      </div>
      <p className="result-message" role="alert">{error}</p>

      <ul className="panel containers">
        {state.computers.map((computer) => (
          <li key={computer.id}>
            <StatusIcon
              tone={computer.is_online ? "good" : computer.last_seen_at ? "critical" : "waiting"}
              size={28}
            />
            <div className="container-name">
              <h2>
                <Link href={`/server?computer=${computer.id}`} className="incident-link">
                  {computer.name}
                </Link>
              </h2>
              {computer.is_local && <p>HealStack runs here</p>}
            </div>
            <div className="container-state">
              <strong>
                {computer.is_online
                  ? "Online"
                  : computer.last_seen_at
                    ? `Silent for ${duration(state.fetchedAt - toMs(computer.last_seen_at))}`
                    : "Waiting for its agent"}
              </strong>
              {computer.latest_metric && (
                <p>
                  {METRICS.map((m) => `${m.name} ${percent(computer.latest_metric![m.key])}`).join(", ")}
                </p>
              )}
            </div>
            {!computer.is_local && (
              <div className="controls">
                {confirming === computer.id ? (
                  <>
                    <button
                      type="button"
                      className="danger"
                      onClick={() => perform(async () => {
                        await removeComputer(computer.id);
                        setConfirming(null);
                      })}
                    >
                      Delete with all its data
                    </button>
                    <button type="button" className="secondary" onClick={() => setConfirming(null)}>
                      Keep
                    </button>
                  </>
                ) : (
                  <button type="button" className="secondary" onClick={() => setConfirming(computer.id)}>
                    Remove
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>

      <section aria-labelledby="add-heading">
        <h2 id="add-heading">Add a computer</h2>
        <form
          className="inline-form"
          onSubmit={(event) => {
            event.preventDefault();
            perform(async () => {
              setAdded(await addComputer(name));
              setName("");
            });
          }}
        >
          <label>
            Name
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={50}
              placeholder="Web server"
              required
            />
          </label>
          <button type="submit" className="primary">Add computer</button>
        </form>

        {added && (
          <div className="panel steps">
            <h3>Start the agent on {added.name}</h3>
            <ol>
              <li>
                Copy <code>agent/healstack_agent.py</code> from the project to that
                computer. It needs Python and <code>python -m pip install psutil</code>.
              </li>
              <li>
                Run these lines there. The token is shown only now, so keep it
                safe.
                <pre>{`# Windows PowerShell\n$env:HEALSTACK_URL = "${window.location.origin}"\n$env:HEALSTACK_TOKEN = "${added.token}"\npython healstack_agent.py`}</pre>
                <pre>{`# Linux and macOS\nexport HEALSTACK_URL="${window.location.origin}"\nexport HEALSTACK_TOKEN="${added.token}"\npython3 healstack_agent.py`}</pre>
              </li>
            </ol>
            {["localhost", "127.0.0.1"].includes(window.location.hostname) && (
              <p>
                HealStack is open at {window.location.host}, which only this
                computer can reach. Other computers can connect once HealStack
                runs on a server with an https:// address. To try it out, run the
                agent on this computer.
              </p>
            )}
          </div>
        )}
      </section>
    </main>
  );
}
