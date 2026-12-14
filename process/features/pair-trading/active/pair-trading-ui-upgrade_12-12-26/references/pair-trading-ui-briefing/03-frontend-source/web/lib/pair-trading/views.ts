// The views that are built. A link is added by the phase that ships its view, so no link ever points at something
// unbuilt; while there is one surface, SectionNav renders nothing.
export interface SectionView {
  id: string;
  href: string;
  label: string;
}

export const VIEWS: readonly SectionView[] = [
  { id: "screen", href: "/pair-trading", label: "Screen" },
  { id: "pair", href: "/pair-trading/pair", label: "Pair" },                 // Phase 04
  { id: "timeline", href: "/pair-trading/timeline", label: "Timeline" },     // Phase 07
];
