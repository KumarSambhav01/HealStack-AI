"use client";

import Link from "next/link";
import { useState } from "react";
import { useAction } from "@/hooks/useAction";
import { useLinkToken } from "@/hooks/useLinkToken";
import { confirmSignUp } from "@/services/api";

/**
 * Needs a press of the button: some mail programs open every link by
 * themselves, which must not count as a confirmation.
 */
export default function ConfirmPage() {
  const token = useLinkToken();
  const { busy, error, run } = useAction();
  const [email, setEmail] = useState("");

  return (
    <main className="card-page">
      <div className="panel">
        {email ? (
          <>
            <h1>Your account is ready</h1>
            <p>Sign in with <strong>{email}</strong> and add your first backend.</p>
            <Link href="/login" className="button primary">Sign in</Link>
          </>
        ) : (
          <>
            <h1>Confirm your email address</h1>
            <p>One click, and your account is ready.</p>
            <p className="form-error" role="alert">
              {error || (token ? "" : "This link is not complete. Open it again from the email.")}
            </p>
            <button
              type="button"
              className="primary"
              disabled={busy || !token}
              onClick={() => run(async () => setEmail((await confirmSignUp(token)).email))}
            >
              Confirm
            </button>
            {error && <p className="form-hint"><Link href="/sign-up">Sign up again</Link></p>}
          </>
        )}
      </div>
    </main>
  );
}
