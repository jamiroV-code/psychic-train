"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { VIEWS, type SectionView } from "@/lib/pair-trading/views";

/** Sub-navigation between built views. Renders nothing while only one surface exists. */
export function SectionNav({ views = VIEWS }: { views?: readonly SectionView[] }) {
  const pathname = usePathname();
  if (views.length < 2) return null;
  return (
    <nav aria-label="Pair Trading views" data-testid="pt-section-nav">
      {views.map((v) => (
        <Link key={v.id} href={v.href} aria-current={pathname === v.href ? "page" : undefined}>
          {v.label}
        </Link>
      ))}
    </nav>
  );
}
