"use client";

import type { ReactNode } from "react";

/** One button of a segmented control or a chart tab (owner mockup 2026-11-21). Styling comes from the section
 *  stylesheet: a segment is the shell's segmented control with the selected one raised; a tab is underlined. */
export function SegButton({ on, testId, onClick, children, role, disabled }: {
  on: boolean; testId: string; onClick: () => void; children: ReactNode; role?: "tab"; disabled?: boolean;
}) {
  return (
    <button type="button" role={role} aria-pressed={role ? undefined : on} aria-selected={role ? on : undefined}
      data-testid={testId} onClick={onClick} disabled={disabled} className={role ? "pt-tab" : undefined}>
      {children}
    </button>
  );
}

/** A labelled control group: the visible label beside one segmented box. */
export function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="pt-control">
      <span className="pt-control__label" aria-hidden="true">{label}</span>
      <div role="group" aria-label={label}>
        {children}
      </div>
    </div>
  );
}
