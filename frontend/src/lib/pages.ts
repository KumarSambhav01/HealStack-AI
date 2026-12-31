/** Pages that work without an account. */
const PUBLIC = ["/", "/login", "/sign-up", "/confirm", "/forgot", "/reset", "/privacy"];

export const isPublic = (path: string) => PUBLIC.includes(path);

/** Pages about the computer HealStack runs on, which only its owner may see. */
export const SERVER_PAGES = [
  { href: "/server", label: "Overview" },
  { href: "/computers", label: "Computers" },
  { href: "/containers", label: "Containers" },
  { href: "/healing", label: "Healing" },
  { href: "/settings", label: "Settings" },
];

export const isServerPage = (path: string) =>
  path.startsWith("/incidents/") || SERVER_PAGES.some((page) => page.href === path);

export const REPOSITORY = "https://github.com/KumarSambhav01/HealStack-AI";
