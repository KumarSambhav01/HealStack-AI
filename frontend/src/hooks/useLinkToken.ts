import { useSyncExternalStore } from "react";

const subscribe = (onChange: () => void) => {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
};

/**
 * The secret from a link in an email. It comes after the #, which browsers
 * never send to a server, so it can't end up in any log.
 */
export const useLinkToken = () =>
  useSyncExternalStore(subscribe, () => window.location.hash.slice(1), () => "");
