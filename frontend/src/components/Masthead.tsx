"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { isServerPage } from "@/lib/pages";
import type { User } from "@/lib/types";
import { Wordmark } from "./Wordmark";

/** The top bar for people who are signed in. */
export function Masthead({ user }: { user: User }) {
  const path = usePathname();
  const links = [
    { href: "/backends", label: "Backends", active: path.startsWith("/backends") },
    ...(user.is_admin
      ? [
          user.monitors_server
            ? { href: "/server", label: "This server", active: isServerPage(path) }
            : { href: "/settings", label: "Users", active: path === "/settings" },
        ]
      : []),
    { href: "/account", label: "Account", active: path === "/account" },
  ];

  return (
    <header className="masthead">
      <div className="masthead-inner">
        <Wordmark href="/backends" />
        <nav aria-label="Main">
          {links.map((link) => (
            <Link key={link.href} href={link.href} aria-current={link.active ? "page" : undefined}>
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
