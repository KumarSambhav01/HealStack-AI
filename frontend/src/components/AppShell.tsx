"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { SessionContext } from "@/context/SessionContext";
import { SystemProvider } from "@/context/SystemContext";
import { usePolling } from "@/hooks/usePolling";
import { isPublic, isServerPage } from "@/lib/pages";
import { getUser } from "@/services/api";
import { Masthead } from "./Masthead";
import { Offline } from "./Offline";
import { PublicShell } from "./PublicShell";
import { ServerBar } from "./ServerBar";

export function AppShell({ children }: { children: React.ReactNode }) {
  return isPublic(usePathname()) ? (
    <PublicShell>{children}</PublicShell>
  ) : (
    <SignedIn>{children}</SignedIn>
  );
}

function SignedIn({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const { data: user, error } = usePolling(getUser, 60_000);
  const wantsServer = isServerPage(path);
  const isRefused =
    user != null &&
    wantsServer &&
    !(user.is_admin && (user.monitors_server || path === "/settings"));

  useEffect(() => {
    if (isRefused) router.replace("/backends");
  }, [isRefused, router]);

  if (!user) {
    return error ? <main className="alone"><Offline /></main> : null;
  }
  if (isRefused) return null;

  return (
    <SessionContext value={user}>
      <Masthead user={user} />
      {wantsServer && user.monitors_server ? (
        <SystemProvider>
          <ServerBar />
          {children}
        </SystemProvider>
      ) : (
        children
      )}
    </SessionContext>
  );
}
