"use client";

import Link from "next/link";
import { BackendForm } from "@/components/BackendForm";
import { Offline } from "@/components/Offline";
import { StatusIcon } from "@/components/StatusIcon";
import { usePolling } from "@/hooks/usePolling";
import { describeBackend, uptimeText } from "@/lib/backends";
import type { Backend } from "@/lib/types";
import { addBackend, getBackends } from "@/services/api";

function heading(backends: Backend[]) {
  const watched = backends.filter((b) => !b.is_paused);
  const down = watched.filter((b) => b.outage);
  if (backends.length === 0) return "Add your first backend";
  if (down.length === 1) return `${down[0].name} is down`;
  if (down.length > 1) return `${down.length} backends are down`;
  if (watched.length === 0) return "All checks are paused";
  return watched.some((b) => b.state === "WAITING")
    ? "Checking your backends"
    : watched.length === 1 ? "Your backend works" : "All your backends work";
}

export default function BackendsPage() {
  const { data, error, refresh } = usePolling(getBackends, 5_000);

  if (!data) return <main>{error && <Offline />}</main>;

  const { backends, limit, fetchedAt } = data;

  return (
    <main>
      <div className="hero">
        <div>
          <h1>{heading(backends)}</h1>
          <p>
            {backends.length === 0
              ? "HealStack opens its address every minute and writes to you when it stops working."
              : "Each one is checked every minute."}
          </p>
        </div>
      </div>
      {error && <Offline />}

      {backends.length > 0 && (
        <ul className="panel containers">
          {backends.map((backend) => {
            const { tone, title, note } = describeBackend(backend, fetchedAt);
            return (
              <li key={backend.id}>
                <StatusIcon tone={tone} size={28} />
                <div className="container-name">
                  <h2>
                    <Link href={`/backends/${backend.id}`} className="incident-link">{backend.name}</Link>
                  </h2>
                  <p className="address">{backend.url}</p>
                </div>
                <div className="container-state">
                  <strong>{title}</strong>
                  <p>{note}</p>
                </div>
                <div className="uptime">
                  <strong>{uptimeText(backend.day)}</strong>
                  {backend.day && <p>worked in 24 hours</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <section aria-labelledby="add-heading">
        {backends.length > 0 && <h2 id="add-heading">Add a backend</h2>}
        {backends.length < limit ? (
          <>
            <BackendForm
              label="Add backend"
              onSave={async (name, url) => {
                await addBackend(name, url);
                refresh();
              }}
            />
            <p className="form-hint">
              Use an address that answers without a login, such as /health. Only
              add backends that are yours or that you may check.
            </p>
          </>
        ) : (
          <p className="lead">You have {limit} backends, which is the limit. Delete one to add another.</p>
        )}
      </section>
    </main>
  );
}
