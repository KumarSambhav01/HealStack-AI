import type { Metadata } from "next";
import { AppShell } from "@/components/AppShell";
import "@fontsource/barlow/400.css";
import "@fontsource/barlow/500.css";
import "@fontsource/barlow/600.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "HealStack AI",
  description: "Checks your backend every minute and tells you when it goes down, and why.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
