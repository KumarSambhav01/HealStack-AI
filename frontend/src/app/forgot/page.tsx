"use client";

import { useState } from "react";
import { useAction } from "@/hooks/useAction";
import { requestReset } from "@/services/api";

export default function ForgotPage() {
  const { busy, error, run } = useAction();
  const [sentTo, setSentTo] = useState("");

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = String(new FormData(event.currentTarget).get("email"));
    run(async () => {
      await requestReset(email);
      setSentTo(email);
    });
  }

  return (
    <main className="card-page">
      {sentTo ? (
        <div className="panel">
          <h1>Check your inbox</h1>
          <p>
            If <strong>{sentTo}</strong> has an account, a link to choose a new
            password is on its way. It works for one hour.
          </p>
        </div>
      ) : (
        <form className="panel" onSubmit={submit}>
          <h1>Forgot your password?</h1>
          <label>
            Email
            <input name="email" type="email" autoComplete="email" required autoFocus />
          </label>
          <p className="form-error" role="alert">{error}</p>
          <button type="submit" className="primary" disabled={busy}>Send me a link</button>
          <p className="form-hint">
            Do you run this site yourself? Use{" "}
            <code>python scripts/create_user.py</code> in the project folder.
          </p>
        </form>
      )}
    </main>
  );
}
