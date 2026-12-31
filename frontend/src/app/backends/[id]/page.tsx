"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { BackendForm } from "@/components/BackendForm";
import { Facts } from "@/components/Facts";
import { Offline } from "@/components/Offline";
import { ResponseChart } from "@/components/ResponseChart";
import { StatusIcon } from "@/components/StatusIcon";
import { useAction } from "@/hooks/useAction";
import { usePolling } from "@/hooks/usePolling";
import { describeBackend, uptimeText } from "@/lib/backends";
import { dateTime, duration, toMs } from "@/lib/format";
import { changeBackend, getBackend, NotFound, removeBackend, type Period } from "@/services/api";

const PERIODS: { key: Period; label: string; hours: number }[] = [
  { key: "day", label: "24 hours", hours: 24 },
  { key: "week", label: "7 days", hours: 7 * 24 },
  { key: "month", label: "30 days", hours: 30 * 24 },
];

export default function BackendPage() {
  const id = Number(useParams<{ id: string }>().id);
  const router = useRouter();
  const [period, setPeriod] = useState<Period>("day");
  const load = useCallback((signal: AbortSignal) => getBackend(id, period, signal), [id, period]);
  const { data, error, refresh } = usePolling(load, 10_000);
  const [isDeleting, setIsDeleting] = useState(false);
  const manage = useAction();

  if (error instanceof NotFound) {
    return (
      <main>
        <div className="hero">
          <div>
            <h1>This backend does not exist</h1>
            <p><Link href="/backends">Back to your backends</Link></p>
          </div>
        </div>
      </main>
    );
  }
  if (!data) return <main>{error && <Offline />}</main>;

  const { backend, fetchedAt } = data;
  const { tone, title, note } = describeBackend(backend, fetchedAt);
  const save = async (changes: { name?: string; url?: string; is_paused?: boolean }) => {
    await changeBackend(id, {
      name: backend.name,
      url: backend.url,
      is_paused: backend.is_paused,
      ...changes,
    });
    refresh();
  };

  return (
    <main>
      <div className="banner">
        <StatusIcon tone={tone} size={48} />
        <div>
          <h1>{backend.name}</h1>
          <p>
            <strong>{title}.</strong> {note}{note.endsWith(".") ? "" : "."}
          </p>
          {backend.outage && <p>{backend.outage.advice}</p>}
          {backend.outage?.evidence && <p>{backend.outage.evidence}</p>}
          <p className="address">{backend.url}</p>
        </div>
      </div>
      {error && <Offline />}

      <Facts
        facts={[
          { label: "Worked in 24 hours", value: uptimeText(backend.day) },
          { label: "In 7 days", value: uptimeText(backend.week) },
          { label: "In 30 days", value: uptimeText(backend.month) },
          ...(backend.day?.response_ms != null
            ? [{ label: "Average answer time", value: `${backend.day.response_ms} ms` }]
            : []),
        ]}
      />

      <section aria-labelledby="time-heading">
        <div className="section-head">
          <h2 id="time-heading">Answer time</h2>
          <div className="ranges" role="group" aria-label="Period">
            {PERIODS.map((p) => (
              <button key={p.key} type="button" aria-pressed={period === p.key} onClick={() => setPeriod(p.key)}>
                {p.label}
              </button>
            ))}
          </div>
        </div>
        <ResponseChart
          points={backend.history}
          hours={PERIODS.find((p) => p.key === data.period)!.hours}
          end={fetchedAt}
        />
      </section>

      <section aria-labelledby="outages-heading">
        <h2 id="outages-heading">Outages</h2>
        {backend.outages.length === 0 ? (
          <p className="panel empty">No outages so far.</p>
        ) : (
          <div className="panel table-scroll">
            <table className="stacking">
              <thead>
                <tr>
                  <th scope="col">Status</th>
                  <th scope="col">Likely cause</th>
                  <th scope="col">Started</th>
                  <th scope="col">Lasted</th>
                </tr>
              </thead>
              <tbody>
                {backend.outages.map((outage) => {
                  const from = toMs(outage.started_at);
                  const to = outage.ended_at ? toMs(outage.ended_at) : fetchedAt;
                  return (
                    <tr key={outage.id} className={outage.ended_at ? undefined : "active"}>
                      <td>
                        <span className="status">
                          <StatusIcon tone={outage.ended_at ? "good" : "critical"} size={18} />
                          {outage.ended_at ? "Over" : "Down"}
                        </span>
                      </td>
                      <td>
                        <strong>{outage.cause}</strong>
                        <p>{outage.advice}</p>
                        {outage.evidence && <p>{outage.evidence}</p>}
                      </td>
                      <td className="nowrap">{dateTime(from)}</td>
                      <td className="nowrap">{duration(to - from)}{!outage.ended_at && " so far"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-labelledby="change-heading">
        <h2 id="change-heading">Change</h2>
        <BackendForm
          key={`${backend.name} ${backend.url}`}
          name={backend.name}
          url={backend.url}
          label="Save"
          onSave={(name, url) => save({ name, url })}
        />
        <div className="controls">
          <button
            type="button"
            className="secondary"
            disabled={manage.busy}
            onClick={() => manage.run(() => save({ is_paused: !backend.is_paused }))}
          >
            {backend.is_paused ? "Continue checks" : "Pause checks"}
          </button>
          {isDeleting ? (
            <>
              <button
                type="button"
                className="danger"
                disabled={manage.busy}
                onClick={() => manage.run(async () => {
                  await removeBackend(id);
                  router.push("/backends");
                })}
              >
                Delete with its history
              </button>
              <button type="button" className="secondary" onClick={() => setIsDeleting(false)}>Keep</button>
            </>
          ) : (
            <button type="button" className="secondary" onClick={() => setIsDeleting(true)}>Delete</button>
          )}
        </div>
        <p className="form-error" role="alert">{manage.error}</p>
      </section>
    </main>
  );
}
