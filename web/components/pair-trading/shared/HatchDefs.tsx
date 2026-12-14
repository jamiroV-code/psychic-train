// Hatch patterns (UI spec 5.1, 5.2, 6.6). One <defs> per page: 45° lines mean missing or not retained (6 px pitch for
// history that does not exist, 4 px for collection gaps), always with the closed-code phrase beside them. The 135°
// 3 px sign hatch marks negative matrix cells; the two never look alike. The line ink is --an-ink-3, which follows the
// theme (and turns light on a Dusk plot surface), so one set of patterns serves both themes.

export const HATCH = {
  /** History that does not exist: 45°, 6 px. */
  missing: { id: "pt-hatch-missing", angle: 45, pitch: 6 },
  /** Collection gap, "not loaded": 45°, 4 px. */
  gap: { id: "pt-hatch-gap", angle: 45, pitch: 4 },
  /** Negative r in the matrix: 135°, 1 px lines, 3 px pitch, drawn over the fill. */
  sign: { id: "pt-hatch-sign", angle: 135, pitch: 3 },
} as const;

export type HatchKind = keyof typeof HATCH;

/** `fill` value for an SVG shape. */
export const hatchFill = (kind: HatchKind) => `url(#${HATCH[kind].id})`;

export function HatchDefs() {
  return (
    <svg width="0" height="0" aria-hidden="true" focusable="false" style={{ position: "absolute" }} data-testid="pt-hatch-defs">
      <defs>
        {Object.values(HATCH).map((h) => (
          <pattern key={h.id} id={h.id} width={h.pitch} height={h.pitch} patternUnits="userSpaceOnUse"
                   patternTransform={`rotate(${h.angle})`} data-pitch={h.pitch} data-angle={h.angle}>
            <line x1="0" y1="0" x2="0" y2={h.pitch} style={{ stroke: "var(--an-ink-3)" }} strokeWidth="1" />
          </pattern>
        ))}
      </defs>
    </svg>
  );
}
