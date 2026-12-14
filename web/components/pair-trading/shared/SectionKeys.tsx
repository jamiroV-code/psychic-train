"use client";

// The section's keymap in React (UI spec 8.7; PLAN D-P1-2, D-P1-8): one keymap per section, one keydown listener on
// the document, the key list (`?`) and the jump palette (Ctrl/Cmd+K). The shell registers the keys whose action it
// ships here; a component registers its own keys with `useKeyBinding` while it is mounted (SelectionBar: `x`;
// CoinTable: `l` and `s` on a focused row). Later slices add keys and palette items the same way.
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { KeyList } from "@/components/pair-trading/shared/KeyList";
import { Palette, type PaletteItem } from "@/components/pair-trading/shared/Palette";
import { createKeymap, type KeyBinding, type Keymap } from "@/lib/pair-trading/keymap";
import { keepQueryHref } from "@/lib/pair-trading/links";
import { quantModeOn, setQuantMode } from "@/lib/pair-trading/quant-mode";
import { VIEWS } from "@/lib/pair-trading/views";

const KeymapContext = createContext<Keymap | null>(null);

/** Register a key while the calling component is mounted; nothing outside a SectionKeys provider. */
export function useKeyBinding(binding: KeyBinding | null): void {
  const keymap = useContext(KeymapContext);
  const latest = useRef(binding);
  latest.current = binding;
  const keys = binding?.keys ?? null;
  const label = binding?.label ?? null;
  useEffect(() => {
    if (!keymap || keys === null || label === null) return;
    return keymap.register({ keys, label, run: (e) => latest.current?.run(e) });
  }, [keymap, keys, label]);
}

const coinRow = (symbol: string) => document.querySelector<HTMLElement>(`[data-testid="pt-detail-${CSS.escape(symbol)}"]`);

/** Focus a Screen row's coin, waiting up to 3 s for the row after a navigation. */
function focusCoinRow(symbol: string): void {
  const until = Date.now() + 3000;
  const look = () => {
    const button = coinRow(symbol);
    if (button) {
      button.scrollIntoView({ block: "center" });
      button.focus();
    } else if (Date.now() < until) requestAnimationFrame(look);
  };
  look();
}

const sectionQuery = () => new URLSearchParams(window.location.search);

export function SectionKeys({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { data } = useUniverse();
  const keymap = useMemo(() => createKeymap(), []);
  const [keyList, setKeyList] = useState(false);
  const [palette, setPalette] = useState(false);

  useEffect(() => {
    const go = (href: string) => () => router.push(keepQueryHref(href, sectionQuery()));
    const offs = [
      ...VIEWS.map((v) => keymap.register({ keys: `g ${v.label[0].toLowerCase()}`, label: `Go to ${v.label}`, run: go(v.href) })),
      keymap.register({ keys: "q", label: "Quant mode on or off", run: () => setQuantMode(!quantModeOn()) }),
      keymap.register({ keys: "?", label: "This key list", run: () => setKeyList(true) }),
      keymap.register({ keys: "mod+k", label: "Jump to a coin or view", run: () => setPalette(true) }),
    ];
    const onKey = (e: KeyboardEvent) => { keymap.handle(e); };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      offs.forEach((off) => off());
    };
  }, [keymap, router]);

  const items = useMemo<PaletteItem[]>(() => [
    ...VIEWS.map((v) => ({ id: `view-${v.id}`, label: v.label, group: "View", run: () => router.push(keepQueryHref(v.href, sectionQuery())) })),
    ...(data?.coins ?? []).map((c) => ({
      id: `coin-${c.symbol}`, label: c.symbol, hint: c.name.value ?? undefined, group: "Coin",
      run: () => {
        if (window.location.pathname !== VIEWS[0].href) router.push(keepQueryHref(VIEWS[0].href, sectionQuery()));
        focusCoinRow(c.symbol);
      },
      focusAfter: () => coinRow(c.symbol),
    })),
  ], [data, router]);

  return (
    <KeymapContext.Provider value={keymap}>
      {children}
      <KeyList keymap={keymap} open={keyList} onOpenChange={setKeyList} />
      <Palette items={items} open={palette} onOpenChange={setPalette} />
    </KeymapContext.Provider>
  );
}
