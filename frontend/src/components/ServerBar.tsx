"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSystem } from "@/context/SystemContext";
import { SERVER_PAGES } from "@/lib/pages";
import { isActive } from "@/lib/types";
import { StatusIcon, type Tone } from "./StatusIcon";

/** The second bar: the pages about this server, and how it is doing. */
export function ServerBar() {
  const path = usePathname();
  const { state, failed } = useSystem();
  const open = state?.incidents.filter(isActive).length ?? 0;

  const [tone, text]: [Tone, string] = failed
    ? ["critical", "Backend offline"]
    : !state
      ? ["waiting", "Connecting"]
      : open === 0
        ? ["good", "No open incidents"]
        : ["critical", `${open} open incident${open > 1 ? "s" : ""}`];

  return (
    <div className="server-bar">
      <nav aria-label="This server">
        {SERVER_PAGES.map((page) => (
          <Link key={page.href} href={page.href} aria-current={path === page.href ? "page" : undefined}>
            {page.label}
          </Link>
        ))}
      </nav>
      <span className="masthead-status" role="status">
        <StatusIcon tone={tone} size={18} />
        {text}
      </span>
    </div>
  );
}
