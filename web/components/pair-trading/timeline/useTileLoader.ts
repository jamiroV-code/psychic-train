"use client";

// Tiled client loading (frozen 10.3; D1b-6). A tile is one window width, aligned to the query range's start; the
// tier is that width, so a zoom asks for its own tiles. The loaded range is the visible window ± one width. Panning
// that keeps the window ± half a width inside the loaded tiles makes no request; leaving it asks only for the tiles
// not yet held. Every request has its own AbortController and a superseded one is aborted. An error keeps what was
// loaded and returns a dated note. Generic: event-detail prefetch keeps the window-width tiles; the context layers
// (Slice 2, D2-3) pass `tilesFor` for calendar tiles with their own ids.
import { useEffect, useRef, useState } from "react";
import type { Win } from "@/components/pair-trading/timeline/layout";

export interface Tile {
  tier: number;             // tile width, ms
  id?: string;              // a calendar tile's own id (`2026-W50`); the key when present
  index: number;
  from: number;
  to: number;
}

export interface TileNote {
  at: number;               // epoch ms of the failure
  message: string;
}

export interface TileLoaderOptions<T> {
  window: Win;
  range: Win;
  /** The data identity: a new key drops every tile and aborts every request. */
  dataKey: string;
  enabled: boolean;
  load: (tile: Tile, signal: AbortSignal) => Promise<T>;
  onLoad: (tile: Tile, data: T) => void;
  /** The tiles covering [from, to] ∩ range (default: window-width tiles aligned to the range start). */
  tilesFor?: (from: number, to: number, range: Win) => Tile[];
}

const tileKey = (t: Pick<Tile, "tier" | "index" | "id">) => t.id ?? `${t.tier}:${t.index}`;

/** The aligned tiles that cover [from, to] ∩ range at this tier. */
export function tilesCovering(from: number, to: number, range: Win, tier: number): Tile[] {
  const a = Math.max(0, Math.floor((Math.max(from, range.from) - range.from) / tier));
  const b = Math.max(a, Math.ceil((Math.min(to, range.to) - range.from) / tier) - 1);
  const out: Tile[] = [];
  for (let i = a; i <= b; i++) out.push({ tier, index: i, from: range.from + i * tier, to: range.from + (i + 1) * tier });
  return out;
}

export function useTileLoader<T>(o: TileLoaderOptions<T>): TileNote | null {
  const opts = useRef(o);
  opts.current = o;
  const held = useRef(new Set<string>());
  const flying = useRef(new Map<string, AbortController>());
  const key = useRef<string | null>(null);
  const [note, setNote] = useState<TileNote | null>(null);

  useEffect(() => {
    if (!o.enabled) return;
    if (key.current !== o.dataKey) {
      for (const c of flying.current.values()) c.abort();
      flying.current.clear();
      held.current.clear();
      key.current = o.dataKey;
    }
    const w = o.window.to - o.window.from;
    const have = (t: Tile) => held.current.has(tileKey(t)) || flying.current.has(tileKey(t));
    const cover = o.tilesFor ?? ((from: number, to: number, range: Win) => tilesCovering(from, to, range, w));
    const need = cover(o.window.from - w / 2, o.window.to + w / 2, o.range);
    if (need.every(have)) return;
    const wanted = cover(o.window.from - w, o.window.to + w, o.range);
    const keep = new Set(wanted.map(tileKey));
    for (const [k, c] of flying.current) {
      if (!keep.has(k)) {
        c.abort();
        flying.current.delete(k);
      }
    }
    for (const t of wanted) {
      if (have(t)) continue;
      const k = tileKey(t);
      const ctl = new AbortController();
      flying.current.set(k, ctl);
      opts.current.load(t, ctl.signal).then(
        (data) => {
          if (ctl.signal.aborted) return;
          flying.current.delete(k);
          held.current.add(k);
          opts.current.onLoad(t, data);
        },
        (err: unknown) => {
          if (ctl.signal.aborted) return;
          flying.current.delete(k);
          setNote({ at: Date.now(), message: err instanceof Error ? err.message : String(err) });
        },
      );
    }
  }, [o.enabled, o.dataKey, o.window.from, o.window.to, o.range.from, o.range.to]);

  // The unmount aborts what is in flight and forgets it, so a remount that keeps this state (React StrictMode in
  // dev, an <Activity> shown again) asks again. Kept in the map, an aborted request read as "flying" and the
  // panel stayed on "loading" with no request out (19-12-26, the Conditions market series).
  useEffect(() => {
    const live = flying.current;
    return () => {
      for (const c of live.values()) c.abort();
      live.clear();
    };
  }, []);

  return note;
}
