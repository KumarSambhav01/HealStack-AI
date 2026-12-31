"use client";

import { createContext, useContext } from "react";
import { usePolling } from "@/hooks/usePolling";
import type { ContainerList } from "@/lib/types";
import { getContainers, getSystemState, type SystemState } from "@/services/api";

interface System {
  state: SystemState | null;
  /** The backend can't be reached. `state` may still hold older data. */
  failed: boolean;
  containers: ContainerList | null;
  refresh: () => void;
}

const SystemContext = createContext<System | null>(null);

/** Loads the shared state once for the top bar and every page. */
export function SystemProvider({ children }: { children: React.ReactNode }) {
  const system = usePolling(getSystemState, 4_000);
  // Separate, because a slow Docker must not hold up the rest.
  const containers = usePolling(getContainers, 5_000);

  return (
    <SystemContext
      value={{
        state: system.data,
        failed: system.error !== null,
        containers: containers.error ? null : containers.data,
        refresh: () => {
          system.refresh();
          containers.refresh();
        },
      }}
    >
      {children}
    </SystemContext>
  );
}

export function useSystem() {
  const system = useContext(SystemContext);
  if (!system) throw new Error("useSystem must be used inside SystemProvider");
  return system;
}
