import type { ReactNode } from "react";
import "./globals.css";
import { FreshnessProvider } from "@/components/freshness/FreshnessProvider";
import { AppNav } from "@/components/shell/AppNav";
import { PALETTE_BOOT_SCRIPT } from "@/lib/palette";

export const metadata = {
  title: {
    default: "justowling",
    template: "%s · justowling",
  },
  description: "Market research tooling: crypto and equities screeners, regime, narrative, pairs, on-chain growth and perpetual futures.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="terminus" data-palette="paper" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: PALETTE_BOOT_SCRIPT }} />
      </head>
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <FreshnessProvider>
          <div className="app-shell">
            <AppNav />
            <div className="app-main" id="main-content" tabIndex={-1}>{children}</div>
          </div>
        </FreshnessProvider>
      </body>
    </html>
  );
}
