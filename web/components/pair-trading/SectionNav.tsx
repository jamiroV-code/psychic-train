"use client";

import { Suspense } from "react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { keepQueryHref } from "@/lib/pair-trading/links";
import type { ParamSource } from "@/lib/pair-trading/selection";
import { VIEWS, type SectionView } from "@/lib/pair-trading/views";

function Links({ views, query }: { views: readonly SectionView[]; query: ParamSource & Iterable<[string, string]> }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Pair Trading views" data-testid="pt-section-nav" className="pt-viewtabs">
      {views.map((v) => (
        <Link key={v.id} href={keepQueryHref(v.href, query)} aria-current={pathname === v.href ? "page" : undefined}>
          {v.label}
        </Link>
      ))}
    </nav>
  );
}

/** View tabs (UI spec 4.1; UI-61) that keep the current query, `tl_asof` included, so switching views keeps the
 *  chosen legs (REF 7). Reads the URL, so it sits under its own `<Suspense>` with the plain links as fallback. */
function KeepQuery({ views }: { views: readonly SectionView[] }) {
  return <Links views={views} query={useSearchParams()} />;
}

/** Sub-navigation between built views. Renders nothing while only one surface exists. */
export function SectionNav({ views = VIEWS }: { views?: readonly SectionView[] }) {
  if (views.length < 2) return null;
  return (
    <Suspense fallback={<Links views={views} query={new URLSearchParams()} />}>
      <KeepQuery views={views} />
    </Suspense>
  );
}
