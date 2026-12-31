"use client";

import { useState } from "react";
import { Offline } from "@/components/Offline";
import { NewPasswordField } from "@/components/PasswordField";
import { StatusIcon } from "@/components/StatusIcon";
import { useAction } from "@/hooks/useAction";
import { usePolling } from "@/hooks/usePolling";
import type { Account } from "@/lib/types";
import {
  changePassword,
  connectTelegram,
  deleteAccount,
  disconnectTelegram,
  finishTelegram,
  getAccount,
  setEmailAlerts,
  signOut,
  testMyAlerts,
} from "@/services/api";

const NAMES: Record<string, string> = { EMAIL: "Email", TELEGRAM: "Telegram" };

export default function AccountPage() {
  const { data: account, error, refresh } = usePolling(getAccount, 60_000);

  if (!account) return <main>{error && <Offline />}</main>;

  return (
    <main>
      <div className="hero">
        <div>
          <h1>Account</h1>
          <p>Signed in as {account.username}.</p>
        </div>
        <button type="button" className="secondary" onClick={signOut}>Sign out</button>
      </div>
      {error && <Offline />}
      <Alerts account={account} onChanged={refresh} />
      <Password />
      {!account.is_admin && <Delete />}
    </main>
  );
}

function Alerts({ account, onChanged }: { account: Account; onChanged: () => void }) {
  const { busy, error, run } = useAction();
  const [link, setLink] = useState("");
  const [result, setResult] = useState("");
  const { EMAIL: email, TELEGRAM: telegram } = account.channels;

  return (
    <section aria-labelledby="alerts-heading">
      <h2 id="alerts-heading">Alerts about your backends</h2>
      <ul className="panel setting-list">
        <li>
          <StatusIcon tone={email ? "good" : "waiting"} size={22} />
          <div>
            <h3>Email</h3>
            <p>
              {email
                ? `Goes to ${email}`
                : !account.email_available
                  ? "This site can't send email yet."
                  : account.email_alerts
                    ? "There is no address for it. Set ALERT_EMAIL_TO in .env."
                    : "Turned off"}
            </p>
          </div>
          {account.email_available && (
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => run(async () => {
                await setEmailAlerts(!account.email_alerts);
                onChanged();
              })}
            >
              {account.email_alerts ? "Turn off" : "Turn on"}
            </button>
          )}
        </li>
        <li>
          <StatusIcon tone={telegram ? "good" : "waiting"} size={22} />
          <div>
            <h3>Telegram</h3>
            {telegram ? (
              <p>Connected</p>
            ) : !account.telegram_available ? (
              <p>This site has no Telegram bot yet.</p>
            ) : link ? (
              <p>
                <a href={link} target="_blank" rel="noreferrer">Open the bot</a>, press{" "}
                <strong>Start</strong> there, then come back and press Finish.
              </p>
            ) : (
              <p>Get alerts in a chat with our bot.</p>
            )}
          </div>
          {account.telegram_available &&
            (telegram ? (
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() => run(async () => {
                  await disconnectTelegram();
                  onChanged();
                })}
              >
                Disconnect
              </button>
            ) : link ? (
              <button
                type="button"
                className="primary"
                disabled={busy}
                onClick={() => run(async () => {
                  await finishTelegram();
                  setLink("");
                  onChanged();
                })}
              >
                Finish
              </button>
            ) : (
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() => run(async () => setLink((await connectTelegram()).url))}
              >
                Connect
              </button>
            ))}
        </li>
      </ul>
      {(email || telegram) && (
        <p>
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => run(async () => {
              setResult("");
              const answers = await testMyAlerts();
              setResult(
                Object.entries(answers)
                  .map(([key, problem]) => `${NAMES[key]}: ${problem || "sent. Check that it arrived."}`)
                  .join(" "),
              );
            })}
          >
            Send a test message
          </button>
        </p>
      )}
      <p className="result-message" role="status">{result}</p>
      <p className="form-error" role="alert">{error}</p>
    </section>
  );
}

function Password() {
  const { busy, error, run } = useAction();
  const [done, setDone] = useState(false);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget;
    const form = new FormData(element);
    setDone(false);
    run(async () => {
      await changePassword(String(form.get("current")), String(form.get("new-password")));
      element.reset();
      setDone(true);
    });
  }

  return (
    <section aria-labelledby="password-heading">
      <h2 id="password-heading">Change your password</h2>
      <form className="narrow-form" onSubmit={submit}>
        <label>
          Current password
          <input name="current" type="password" autoComplete="current-password" required />
        </label>
        <NewPasswordField label="New password" />
        <p className="form-error" role="alert">{error}</p>
        <button type="submit" className="secondary" disabled={busy}>Save new password</button>
        <p role="status">{done && "Saved. All your other browsers were signed out."}</p>
      </form>
    </section>
  );
}

function Delete() {
  const { busy, error, run } = useAction();
  const [isOpen, setIsOpen] = useState(false);

  return (
    <section aria-labelledby="delete-heading">
      <h2 id="delete-heading">Delete your account</h2>
      <p className="lead">This also deletes your backends and their history. It can&apos;t be undone.</p>
      {isOpen ? (
        <form
          className="narrow-form"
          onSubmit={(event) => {
            event.preventDefault();
            const password = String(new FormData(event.currentTarget).get("password"));
            run(async () => {
              await deleteAccount(password);
              window.location.assign("/");
            });
          }}
        >
          <label>
            Your password
            <input name="password" type="password" autoComplete="current-password" required autoFocus />
          </label>
          <p className="form-error" role="alert">{error}</p>
          <div className="controls">
            <button type="submit" className="danger" disabled={busy}>Delete my account</button>
            <button type="button" className="secondary" onClick={() => setIsOpen(false)}>Keep it</button>
          </div>
        </form>
      ) : (
        <button type="button" className="secondary" onClick={() => setIsOpen(true)}>Delete account</button>
      )}
    </section>
  );
}
