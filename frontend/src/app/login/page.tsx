"use client";

import Link from "next/link";
import { useAction } from "@/hooks/useAction";
import { useSiteOptions } from "@/hooks/useSiteOptions";
import { signIn } from "@/services/api";

export default function LoginPage() {
  const { busy, error, run } = useAction();
  const options = useSiteOptions();

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      await signIn(String(form.get("username")), String(form.get("password")));
      // A full page load, so nothing from before the login is left over.
      window.location.assign("/backends");
    });
  }

  return (
    <main className="card-page">
      <form className="panel" onSubmit={submit}>
        <h1>Sign in</h1>
        <label>
          Email or user name
          <input name="username" autoComplete="username" required autoFocus />
        </label>
        <label>
          Password
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        <p className="form-error" role="alert">{error}</p>
        <button type="submit" className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="form-hint"><Link href="/forgot">Forgot your password?</Link></p>
        {options?.sign_up_open && (
          <p className="form-hint">New here? <Link href="/sign-up">Create an account</Link></p>
        )}
      </form>
    </main>
  );
}
