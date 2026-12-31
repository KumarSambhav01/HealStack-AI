"use client";

import Link from "next/link";
import { useState } from "react";
import { Offline } from "@/components/Offline";
import { StatusIcon, type Tone } from "@/components/StatusIcon";
import { Users } from "@/components/Users";
import { useUser } from "@/context/SessionContext";
import { usePolling } from "@/hooks/usePolling";
import { dateTime, toMs } from "@/lib/format";
import { getSettings, sendTestAlerts } from "@/services/api";

const CHANNELS = [
  { key: "TELEGRAM", name: "Telegram", settings: "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID" },
  { key: "EMAIL", name: "Email", settings: "SMTP_HOST, SMTP_USER, SMTP_PASSWORD and ALERT_EMAIL_TO" },
];

const DELIVERY: Record<string, { tone: Tone; label: string }> = {
  SENT: { tone: "good", label: "Sent" },
  PENDING: { tone: "waiting", label: "Waiting" },
  FAILED: { tone: "critical", label: "Failed" },
};

const channelName = (key: string) => CHANNELS.find((c) => c.key === key)?.name ?? key;

export default function SettingsPage() {
  return useUser().monitors_server ? (
    <ServerSettings />
  ) : (
    <main>
      <div className="hero"><h1>Users</h1></div>
      <Users />
    </main>
  );
}

function ServerSettings() {
  const { data, error } = usePolling(getSettings, 5_000);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState("");

  async function test() {
    setBusy(true);
    setResult("");
    try {
      const answers = await sendTestAlerts();
      setResult(
        Object.entries(answers)
          .map(([key, problem]) => `${channelName(key)}: ${problem || "sent. Check that it arrived."}`)
          .join(" "),
      );
    } catch (reason) {
      setResult(reason instanceof Error ? reason.message : String(reason));
    }
    setBusy(false);
  }

  return (
    <main>
      <div className="hero">
        <div>
          <h1>Settings</h1>
          <p>For HealStack on this server. Your own alerts are under Account.</p>
        </div>
      </div>
      {error && <Offline />}

      {data && (
        <>
          <Users />

          <section aria-labelledby="alerts-heading">
            <h2 id="alerts-heading">Alerts about this server</h2>
            <p className="lead">
              HealStack writes to you when an incident opens, when it is fixed,
              and when healing did not help.
            </p>
            <ul className="panel setting-list">
              {CHANNELS.map((channel) => {
                const on = data.alert_channels.includes(channel.key);
                return (
                  <li key={channel.key}>
                    <StatusIcon tone={on ? "good" : "waiting"} size={22} />
                    <div>
                      <h3>{channel.name}</h3>
                      <p>
                        {on
                          ? "Set up"
                          : `Not set up. Add ${channel.settings} to .env, then restart the backend.`}
                      </p>
                    </div>
                  </li>
                );
              })}
            </ul>
            {data.alert_channels.length > 0 && (
              <p>
                <button type="button" className="secondary" disabled={busy} onClick={test}>
                  {busy ? "Sending…" : "Send a test message"}
                </button>
              </p>
            )}
            <p className="result-message" role="status">{result}</p>

            {data.recent_alerts.length > 0 && (
              <div className="panel table-scroll">
                <table className="stacking">
                  <thead>
                    <tr>
                      <th scope="col">Status</th>
                      <th scope="col">Message</th>
                      <th scope="col">Sent by</th>
                      <th scope="col">Created</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_alerts.map((alert) => (
                      <tr key={alert.id}>
                        <td>
                          <span className="status">
                            <StatusIcon tone={DELIVERY[alert.status].tone} size={18} />
                            {DELIVERY[alert.status].label}
                          </span>
                        </td>
                        <td>
                          <Link href={`/incidents/${alert.incident_id}`} className="incident-link">
                            {alert.subject}
                          </Link>
                          {alert.error && <p>{alert.error}</p>}
                        </td>
                        <td>{channelName(alert.channel)}</td>
                        <td className="nowrap">{dateTime(toMs(alert.created_at))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section aria-labelledby="ai-heading">
            <h2 id="ai-heading">AI summaries</h2>
            <ul className="panel setting-list">
              <li>
                <StatusIcon tone={data.ai_model ? "good" : "waiting"} size={22} />
                <div>
                  <h3>{data.ai_model ?? "No model"}</h3>
                  <p>
                    {data.ai_model
                      ? "Open an incident to have it summarized. The model only describes what HealStack found. It never decides what is healed."
                      : "Add AI_BASE_URL and AI_MODEL to .env, then restart the backend. The README explains how to do it for free with a model on your own computer."}
                  </p>
                </div>
              </li>
            </ul>
          </section>
        </>
      )}
    </main>
  );
}
