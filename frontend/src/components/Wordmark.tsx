import Link from "next/link";

export function Wordmark({ href }: { href: string }) {
  return (
    <Link href={href} className="wordmark">
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
        <rect width="28" height="28" rx="7" />
        <path d="M4 15h5l2.5-7 5 13 2.5-6h5" />
      </svg>
      HealStack AI
    </Link>
  );
}
