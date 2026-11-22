"use client";

import type { CSSProperties, ReactNode } from "react";

const BASE: CSSProperties = {
  padding: "3px 10px",
  border: "1px solid #4b5563",
  marginLeft: -1,
  background: "transparent",
  color: "inherit",
  cursor: "pointer",
};
const ON: CSSProperties = { ...BASE, background: "#374151", borderColor: "#9ca3af", fontWeight: 600 };

/** One button of a segmented control; the selected one is filled (owner mockup 2026-11-21). */
export function SegButton({ on, testId, onClick, children, role, disabled }: {
  on: boolean; testId: string; onClick: () => void; children: ReactNode; role?: "tab"; disabled?: boolean;
}) {
  return (
    <button type="button" role={role} aria-pressed={role ? undefined : on} aria-selected={role ? on : undefined}
      data-testid={testId} onClick={onClick} disabled={disabled} style={on ? ON : BASE}>
      {children}
    </button>
  );
}

/** A labelled control group with visible separation from its neighbours. */
export function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} style={{ display: "inline-flex", alignItems: "center", gap: 0,
      marginRight: 20, marginBottom: 6 }}>
      <span style={{ marginRight: 8, opacity: 0.75 }}>{label}</span>
      {children}
    </div>
  );
}
