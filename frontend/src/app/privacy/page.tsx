"use client";

import { useSiteOptions } from "@/hooks/useSiteOptions";

export default function PrivacyPage() {
  const options = useSiteOptions();

  return (
    <main className="reading">
      <h1>Privacy</h1>

      <h2>What is stored</h2>
      <ul>
        <li>Your email address, and your password as a hash that can&apos;t be turned back into it.</li>
        <li>The names and addresses of the backends you add.</li>
        <li>
          For each check: the time, the status code, how long the answer took and
          what went wrong. The content of your backend&apos;s answers is never read.
        </li>
        <li>The outages that were found, and the alerts sent to you.</li>
        <li>If you connect Telegram, the number of your chat with the bot.</li>
      </ul>
      <p>
        Checks are deleted after 30 days unless the owner of this site has chosen
        another period.
      </p>

      <h2>Cookies</h2>
      <p>
        One cookie keeps you signed in for seven days. There is no tracking and
        no advertising.
      </p>

      <h2>Who else receives data</h2>
      <p>
        Emails go through this site&apos;s mail provider, and Telegram alerts
        through Telegram. Nothing is sold or passed on for other purposes.
      </p>

      <h2>Who can see it</h2>
      <p>
        Other users can&apos;t see your backends. The owner of this site sees your
        email address and how many backends you have in the user list, and has
        technical access to the database.
      </p>

      <h2>Delete everything</h2>
      <p>
        Under <strong>Account</strong> you can delete your account. This removes
        everything listed above right away. Copies in backups stay until those
        are replaced.
      </p>

      {options?.contact_email && (
        <>
          <h2>Questions</h2>
          <p>
            Write to <a href={`mailto:${options.contact_email}`}>{options.contact_email}</a>.
          </p>
        </>
      )}
    </main>
  );
}
