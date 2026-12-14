"use client";

import { useEffect, useState } from "react";
import { applyPalette, readPalette, type Palette } from "@/lib/palette";

export function ThemeToggle() {
  // The head script knows the saved mode before hydration. Do not announce a
  // different selected mode until the client can read it.
  const [palette, setPalette] = useState<Palette | null>(null);
  useEffect(() => setPalette(readPalette()), []);

  function choose(next: Palette) {
    applyPalette(next);
    setPalette(next);
  }

  return (
    <div className="palette-toggle" role="group" aria-label="Color palette">
      <button type="button" value="paper" className="palette-toggle__button" aria-pressed={palette === null ? undefined : palette === "paper"} onClick={() => choose("paper")}>
        Paper
      </button>
      <button type="button" value="dusk" className="palette-toggle__button" aria-pressed={palette === null ? undefined : palette === "dusk"} onClick={() => choose("dusk")}>
        Dusk
      </button>
    </div>
  );
}
