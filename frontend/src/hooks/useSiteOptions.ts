import { useEffect, useState } from "react";
import type { SiteOptions } from "@/lib/types";
import { getOptions } from "@/services/api";

// One request is enough for the whole visit.
let loading: Promise<SiteOptions | null> | null = null;

/** What this site offers to visitors, or null while that is unknown. */
export function useSiteOptions() {
  const [options, setOptions] = useState<SiteOptions | null>(null);

  useEffect(() => {
    let isGone = false;
    loading ??= getOptions().catch(() => {
      loading = null; // so that the next page tries again
      return null;
    });
    loading.then((value) => {
      if (!isGone) setOptions(value);
    });
    return () => {
      isGone = true;
    };
  }, []);

  return options;
}
