"use client";

// Jump palette (UI spec 8.7; PLAN D-P1-8): Ctrl/Cmd+K opens a WAI-ARIA combobox (an input with a listbox popup) in a
// Skeleton Dialog. Its sources now are the views and the coins of the list; the pair scan (PT-UI-3) and the journal
// (PT-UI-5) add theirs. The list is in the given order, filtered by the typed text; nothing is ranked.
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Drawer } from "@/components/pair-trading/shared/Drawer";

export interface PaletteItem {
  id: string;
  label: string;
  hint?: string;
  group: string;
  run: () => void;
  /** Where focus goes once the palette has closed (a coin's row); null or absent: back to the opener. */
  focusAfter?: () => HTMLElement | null;
}

const MAX_SHOWN = 50;

export function Palette({ items, open, onOpenChange }: {
  items: readonly PaletteItem[]; open: boolean; onOpenChange: (open: boolean) => void;
}) {
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement | null>(null);
  const listId = useId();
  // The picked item: its `focusAfter` is where the dialog returns focus on close. While the dialog's focus trap is
  // active an item's `run` cannot move focus out of it, so the trap itself must hand focus to the target.
  const picked = useRef<PaletteItem | null>(null);
  useEffect(() => {
    if (open) picked.current = null;
  }, [open]);

  const shown = useMemo(() => {
    const t = text.trim().toLowerCase();
    const hits = t ? items.filter((i) => i.label.toLowerCase().includes(t) || i.hint?.toLowerCase().includes(t)) : items;
    return hits.slice(0, MAX_SHOWN);
  }, [items, text]);
  const current = Math.min(active, Math.max(0, shown.length - 1));

  const close = (next: boolean) => {
    onOpenChange(next);
    if (!next) {
      setText("");
      setActive(0);
    }
  };
  const pick = (item: PaletteItem | undefined) => {
    if (!item) return;
    picked.current = item;
    close(false);
    item.run();
  };
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") setActive(Math.min(shown.length - 1, current + 1));
    else if (e.key === "ArrowUp") setActive(Math.max(0, current - 1));
    else if (e.key === "Home") setActive(0);
    else if (e.key === "End") setActive(Math.max(0, shown.length - 1));
    else if (e.key === "Enter") pick(shown[current]);
    else return;
    e.preventDefault();
  };
  const optionId = (i: number) => `${listId}-opt-${i}`;

  return (
    <Drawer open={open} onOpenChange={close} title="Jump to" size="center" testId="pt-palette"
            initialFocus={() => input.current} finalFocus={() => picked.current?.focusAfter?.() ?? null}>
      <input ref={input} type="text" role="combobox" aria-label="Coin or view" aria-expanded={shown.length > 0}
             aria-controls={listId} aria-autocomplete="list" autoComplete="off" spellCheck={false}
             aria-activedescendant={shown.length ? optionId(current) : undefined} data-testid="pt-palette-input"
             value={text} onChange={(e) => { setText(e.target.value); setActive(0); }} onKeyDown={onKey}
             className="pt-palette__input" />
      <ul id={listId} role="listbox" aria-label="Matches" className="pt-palette__list" data-testid="pt-palette-list">
        {shown.map((item, i) => (
          <li key={item.id} id={optionId(i)} role="option" aria-selected={i === current} data-testid={`pt-palette-${item.id}`}
              onMouseDown={(e) => e.preventDefault()} onClick={() => pick(item)}>
            <span className="pt-palette__label">{item.label}</span>
            {item.hint && <span className="pt-muted"> {item.hint}</span>}
            <span className="pt-meta pt-palette__group">{item.group}</span>
          </li>
        ))}
      </ul>
      {shown.length === 0 && <p className="pt-meta" data-testid="pt-palette-empty">No coin or view matches “{text}”.</p>}
    </Drawer>
  );
}
