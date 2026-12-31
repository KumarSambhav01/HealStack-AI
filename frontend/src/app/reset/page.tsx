"use client";

import Link from "next/link";
import { useState } from "react";
import { NewPasswordField } from "@/components/PasswordField";
import { useAction } from "@/hooks/useAction";
import { useLinkToken } from "@/hooks/useLinkToken";
import { resetPassword } from "@/services/api";

export default function ResetPage() {
  const token = useLinkToken();
  const { busy, error, run } = useAction();
  const [done, setDone] = useState(false);

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = String(new FormData(event.currentTarget).get("new-password"));
    run(async () => {
      await resetPassword(token, password);
      setDone(true);
    });
  }

  return (
    <main className="card-page">
      {done ? (
        <div className="panel">
          <h1>New password saved</h1>
          <p>You were signed out everywhere.</p>
          <Link href="/login" className="button primary">Sign in</Link>
        </div>
      ) : (
        <form className="panel" onSubmit={submit}>
          <h1>Choose a new password</h1>
          <NewPasswordField label="New password" />
          <p className="form-error" role="alert">
            {error || (token ? "" : "This link is not complete. Open it again from the email.")}
          </p>
          <button type="submit" className="primary" disabled={busy || !token}>Save password</button>
          {error && <p className="form-hint"><Link href="/forgot">Get a new link</Link></p>}
        </form>
      )}
    </main>
  );
}
