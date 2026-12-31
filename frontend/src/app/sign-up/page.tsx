"use client";

import Link from "next/link";
import { useState } from "react";
import { NewPasswordField } from "@/components/PasswordField";
import { useAction } from "@/hooks/useAction";
import { useSiteOptions } from "@/hooks/useSiteOptions";
import { signUp } from "@/services/api";

export default function SignUpPage() {
  const { busy, error, run } = useAction();
  const options = useSiteOptions();
  const [sentTo, setSentTo] = useState("");

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    run(async () => {
      await signUp(email, String(form.get("new-password")));
      setSentTo(email);
    });
  }

  if (sentTo) {
    return (
      <main className="card-page">
        <div className="panel">
          <h1>Check your inbox</h1>
          <p>
            We sent a link to <strong>{sentTo}</strong>. Open it within 24 hours
            to finish signing up.
          </p>
          <p className="form-hint">
            Nothing there after a few minutes? Look in the spam folder, or{" "}
            <button type="button" className="as-link" onClick={() => setSentTo("")}>
              try again
            </button>
            .
          </p>
        </div>
      </main>
    );
  }

  if (options && !options.sign_up_open) {
    return (
      <main className="card-page">
        <div className="panel">
          <h1>Sign-up is closed</h1>
          <p>This site does not accept new accounts right now.</p>
        </div>
      </main>
    );
  }

  return (
    <main className="card-page">
      <form className="panel" onSubmit={submit}>
        <h1>Create an account</h1>
        <label>
          Email
          <input name="email" type="email" autoComplete="email" maxLength={254} required autoFocus />
          <span className="field-hint">Alerts go to this address</span>
        </label>
        <NewPasswordField />
        <p className="form-error" role="alert">{error}</p>
        <button type="submit" className="primary" disabled={busy}>
          {busy ? "One moment…" : "Create account"}
        </button>
        <p className="form-hint">
          Already have one? <Link href="/login">Sign in</Link>. What we store is
          on the <Link href="/privacy">privacy page</Link>.
        </p>
      </form>
    </main>
  );
}
