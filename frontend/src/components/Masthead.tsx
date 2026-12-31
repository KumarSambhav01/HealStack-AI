"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  { href: "/", label: "Dashboard" },
  { href: "/healing", label: "Healing" },
];

export function Masthead() {
  const pathname = usePathname();

  return (
    <header className="masthead">
      <span className="wordmark">HealStack AI</span>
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
    </header>
  );
}
