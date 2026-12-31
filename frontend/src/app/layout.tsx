import type { Metadata } from "next";
import { Masthead } from "@/components/Masthead";
import "@fontsource/barlow/400.css";
import "@fontsource/barlow/500.css";
import "@fontsource/barlow/600.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "HealStack AI",
  description: "Live infrastructure health and incidents",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="page">
          <Masthead />
          {children}
        </div>
      </body>
    </html>
  );
}
