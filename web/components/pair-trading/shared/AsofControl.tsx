"use client";

// Section-wide "As known on" (UI spec 4.1, UI-10; PT-UI-2a D-P2-4): one control in the shell writes the timetable's
// own `tl_asof` (frozen 4.5) through `view-params.ts`, with `router.replace` and every other key kept, so every page
// and every `links.ts` link reads the same value. The banner prints frozen 4.5's sentence exactly, plus "The share uses
// today's coin list." while a view on the page shows `share-above-average` (it reports so through
// `useAsofShareShown`). No other element writes `tl_asof`.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { readAsof, writeAsof } from "@/lib/pair-trading/view-params";

const SHARE_NOTE = " The share uses today's coin list.";

interface ShareApi { add: () => () => void }
const ShareRegistry = createContext<ShareApi | null>(null);
const ShareShown = createContext(false);

/** Wraps the shell and the view, so a view can tell the shell banner that it shows the share. */
export function AsofProvider({ children }: { children: ReactNode }) {
  const [count, setCount] = useState(0);
  const api = useMemo<ShareApi>(() => ({
    add: () => {
      setCount((n) => n + 1);
      return () => setCount((n) => n - 1);
    },
  }), []);
  return (
    <ShareRegistry.Provider value={api}>
      <ShareShown.Provider value={count > 0}>{children}</ShareShown.Provider>
    </ShareRegistry.Provider>
  );
}

/** A view reports that `share-above-average` is shown on the page while `active` is true. */
export function useAsofShareShown(active: boolean): void {
  const reg = useContext(ShareRegistry);
  useEffect(() => {
    if (!active || !reg) return;
    return reg.add();
  }, [active, reg]);
}

/** The frozen 4.5 banner sentence for an instant ("As known on 2026-12-05 00:00 UTC. ..."). */
export function asofSentence(asof: string, shareShown: boolean): string {
  return `As known on ${asof.slice(0, 16).replace("T", " ")} UTC. Events and values first seen later are hidden.`
    + (shareShown ? SHARE_NOTE : "");
}

/** `YYYY-MM-DDTHH:MM` (a datetime-local value read as UTC) -> `YYYY-MM-DDTHH:MM:00Z`; null when malformed. */
export function utcInstant(local: string): string | null {
  return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(local) && !Number.isNaN(Date.parse(`${local}:00Z`)) ? `${local}:00Z` : null;
}

/** The banner, shown on every page while `tl_asof` is set. */
export function AsofBanner() {
  const { asof } = readAsof(useSearchParams());
  const share = useContext(ShareShown);
  if (!asof) return null;
  return <p className="pt-asof-banner" role="status" data-testid="pt-asof-banner">{asofSentence(asof, share)}</p>;
}

/** The control: a UTC date-time, Set and Live. A value that is not a UTC instant is refused with the parser's note. */
export function AsofControl() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const { asof, note } = readAsof(params);
  const [text, setText] = useState(asof ? asof.slice(0, 16) : "");
  const [refused, setRefused] = useState<string | null>(null);
  useEffect(() => setText(asof ? asof.slice(0, 16) : ""), [asof]);

  const write = (value: string | null) => {
    const q = writeAsof(new URLSearchParams(params.toString()), value);
    const s = q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
    router.replace(s ? `${pathname}?${s}` : pathname, { scroll: false });
  };

  return (
    <form className="pt-asof" data-testid="pt-asof" aria-label="As known on" onSubmit={(e) => {
      e.preventDefault();
      const value = utcInstant(text);
      const checked = readAsof({ get: () => value ?? text });
      if (!checked.asof) {
        setRefused(checked.note ?? `"As known on" value "${text}" is not a UTC instant and was dropped.`);
        return;
      }
      setRefused(null);
      write(checked.asof);
    }}>
      <label>
        As known on (UTC){" "}
        <input type="datetime-local" data-testid="pt-asof-input" value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <button type="submit" data-testid="pt-asof-set">Set</button>
      <button type="button" data-testid="pt-asof-live" disabled={!asof} onClick={() => { setRefused(null); write(null); }}>
        Live
      </button>
      <span className="pt-meta" data-testid="pt-asof-state">{asof ? "" : "live"}</span>
      {(refused ?? note) && <span className="pt-meta" role="status" data-testid="pt-asof-note">{refused ?? note}</span>}
    </form>
  );
}
