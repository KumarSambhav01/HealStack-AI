"use client";

import Link from "next/link";
import { useSiteOptions } from "@/hooks/useSiteOptions";
import { Wordmark } from "./Wordmark";

/** The frame around the pages that work without an account. */
export function PublicShell({ children }: { children: React.ReactNode }) {
  const options = useSiteOptions();

  return (
    <div className="public">
      <header className="public-head">
        <Wordmark href="/" />
        <div>
          <Link href="/login" className="button secondary">Sign in</Link>
          {options?.sign_up_open && (
            <Link href="/sign-up" className="button primary">Sign up</Link>
          )}
        </div>
      </header>
      {children}
      <footer className="public-foot">
        <Link href="/privacy">Privacy</Link>
        {options?.contact_email && (
          <a href={`mailto:${options.contact_email}`}>Contact</a>
        )}
      </footer>
    </div>
  );
}
