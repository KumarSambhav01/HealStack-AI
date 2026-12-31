"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSystem } from "@/context/SystemContext";
import { isActive } from "@/lib/types";
import { StatusIcon, type Tone } from "./StatusIcon";

const PAGES = [
  { href: "/", label: "Dashboard" },
  { href: "/containers", label: "Containers" },
  { href: "/healing", label: "Healing" },
];

export function Masthead() {
  const pathname = usePathname();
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
    <header className="masthead">
      <div className="masthead-inner">
        <Link href="/" className="wordmark">
          <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
            <rect width="28" height="28" rx="7" />
            <path d="M4 15h5l2.5-7 5 13 2.5-6h5" />
          </svg>
          HealStack AI
        </Link>
        <nav aria-label="Pages">
          {PAGES.map((page) => (
            <Link
              key={page.href}
              href={page.href}
              aria-current={pathname === page.href ? "page" : undefined}
            >
              {page.label}
            </Link>
          ))}
        </nav>
        <span className="masthead-status" role="status">
          <StatusIcon tone={tone} size={18} />
          {text}
        </span>
      </div>
    </header>
  );
}
