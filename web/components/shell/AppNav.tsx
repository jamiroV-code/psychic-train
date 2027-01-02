"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { OwlMark } from "@/components/brand/OwlMark";
import { ThemeToggle } from "@/components/shell/ThemeToggle";

/** Persistent research routes; no inferred data-health indicator. */
const ROUTES = [
  { href: "/screener", label: "Screener" },
  { href: "/equities", label: "Equities" },
  { href: "/regime", label: "Regime" },
  { href: "/bitcoin-context", label: "Bitcoin Context" },
  { href: "/narrative", label: "Narrative" },
  { href: "/pairs", label: "Pairs" },
  { href: "/pair-trading", label: "Pair Trading" },
  { href: "/onchain", label: "On-chain" },
  { href: "/perp", label: "Perp" },
  { href: "/research/direction", label: "Compass history" },
  { href: "/system", label: "System" },
  { href: "/workbench", label: "Workbench" },
  { href: "/backtest", label: "Backtest" },
] as const;

export function AppNav() {
  const pathname = usePathname();

  return (
    <aside className="app-rail">
      <Link href="/" className="app-rail__brand">
        <OwlMark size={32} />
        <span className="app-rail__wordmark brand-wordmark">justowling</span>
      </Link>

      <nav className="app-rail__routes" aria-label="Main">
        {ROUTES.map((route) => {
          // `/pairs` must stay current on `/pairs/BTC/ETH` too.
          const active = pathname === route.href || pathname.startsWith(`${route.href}/`);
          return (
            <Link
              key={route.href}
              href={route.href}
              className="app-rail__link"
              aria-current={active ? "page" : undefined}
              data-testid={`nav-link-${route.href.slice(1)}`}
            >
              {route.label}
            </Link>
          );
        })}
      </nav>
      <ThemeToggle />
    </aside>
  );
}
