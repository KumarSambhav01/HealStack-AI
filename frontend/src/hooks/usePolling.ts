import { useCallback, useEffect, useState } from "react";

/**
 * Calls `load` now and again `intervalMs` after each answer.
 * `load` must be stable (wrap it in useCallback); a new one restarts polling.
 * `refresh` loads again right away. The last good data is kept when a later request fails.
 */
export function usePolling<T>(
  load: (signal: AbortSignal) => Promise<T>,
  intervalMs: number,
) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);

  const [round, setRound] = useState(0);
  const refresh = useCallback(() => setRound((n) => n + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;

    async function run() {
      // Nobody is looking, so don't keep the server busy.
      if (document.hidden) {
        timer = setTimeout(run, 1_000);
        return;
      }
      try {
        const result = await load(controller.signal);
        if (controller.signal.aborted) return;
        setData(result);
        setError(null);
      } catch (reason) {
        if (controller.signal.aborted) return;
        setError(reason instanceof Error ? reason : new Error(String(reason)));
      }
      timer = setTimeout(run, intervalMs);
    }

    run();

    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [load, intervalMs, round]);

  return { data, error, refresh };
}
