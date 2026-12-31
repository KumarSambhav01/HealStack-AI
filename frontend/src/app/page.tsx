"use client";

import Link from "next/link";
import { useEffect } from "react";
import { StatusIcon } from "@/components/StatusIcon";
import { useSiteOptions } from "@/hooks/useSiteOptions";
import { REPOSITORY } from "@/lib/pages";
import { getUser } from "@/services/api";

export default function FrontPage() {
  const options = useSiteOptions();

  // People who are signed in want to see their backends.
  useEffect(() => {
    const controller = new AbortController();
    getUser(controller.signal)
      .then(() => window.location.replace("/backends"))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  return (
    <main className="front">
      <section className="front-top">
        <div>
          <h1>Know when your backend goes down, and why</h1>
          <p>
            HealStack opens your API every minute. When it stops working, you get
            a message with the likely cause and what to look at first.
          </p>
          {options?.sign_up_open ? (
            <Link href="/sign-up" className="button primary large">Check my backend</Link>
          ) : (
            <Link href="/login" className="button primary large">Sign in</Link>
          )}
          {options?.sign_up_open && (
            <p className="front-note">
              Up to {options.backends_per_user} backends. You only need an email address.
            </p>
          )}
        </div>

        <figure>
          <figcaption>What an alert looks like</figcaption>
          <div className="panel message">
            <p className="message-title">
              <StatusIcon tone="critical" size={22} />
              Shop API is down
            </p>
            <p>https://api.shop.example/health</p>
            <p>
              Your program does not answer the web server in front of it (status
              502). It may have crashed, be overloaded or still be starting. The
              web server itself works.
            </p>
            <p>
              Its answers had become slower just before: 2100 ms, where 140 ms is
              typical. That often means it was overloaded.
            </p>
          </div>
          <div className="panel message">
            <p className="message-title">
              <StatusIcon tone="good" size={22} />
              Shop API works again
            </p>
            <p>It was down for 6 min.</p>
          </div>
        </figure>
      </section>

      <section className="front-points">
        <div>
          <h2>Nothing to install</h2>
          <p>
            Add the address of your API. An address such as /health that answers
            without a login is best.
          </p>
        </div>
        <div>
          <h2>Few false alarms</h2>
          <p>
            One failed check is repeated after 20 seconds. Only when that fails
            too do you get a message, by email or Telegram.
          </p>
        </div>
        <div>
          <h2>Repairs itself on your server</h2>
          <p>
            Run HealStack yourself and it also restarts crashed Docker
            containers. It is open source: <a href={REPOSITORY}>see the code</a>.
          </p>
        </div>
      </section>
    </main>
  );
}
