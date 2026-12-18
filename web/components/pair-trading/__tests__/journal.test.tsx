import { describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { JournalTray, studyAllowed, useJournal, type Journal } from "@/components/pair-trading/shared/JournalTray";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import {
  CAP_BYTES, JOURNAL_KEY, PREREG_KEY, addLook, canonical, definitionHash, exportJournal, importJournal, load, migrate,
  save, type JournalDoc, type KeyValueStore,
} from "@/lib/pair-trading/journal";

function fakeStore(init: Record<string, string> = {}, quota = Infinity): KeyValueStore & { data: Map<string, string> } {
  const data = new Map(Object.entries(init));
  return {
    data,
    getItem: (k) => data.get(k) ?? null,
    setItem: (k, v) => {
      if (v.length > quota) throw new DOMException("full", "QuotaExceededError");
      data.set(k, v);
    },
  };
}

const entry = (id: string, over = {}) => ({
  id, created_at: "2026-12-01T00:00:00Z", question: "q", view_url: "/pair-trading/timeline", asof: null,
  index_as_of: "2026-12-01T00:00:00Z", content_sha256: null, notes: "", outcome_text: "", looks: [], ...over,
});

describe("journal storage (UI-52)", () => {
  it("migrates v0 to v1 and keeps v1 as is", () => {
    const r = migrate({ entries: [{ id: "a", created_at: "x", question: "", view_url: "/", asof: null, notes: "" }] });
    expect(r.state).toBe("ok");
    if (r.state === "ok") expect(r.doc.entries[0]).toMatchObject({ looks: [], outcome_text: "", content_sha256: null });
    expect(migrate({ v: 1, entries: [entry("a")] })).toEqual({ state: "ok", doc: { v: 1, entries: [entry("a")] } });
  });

  it("never overwrites a newer version", () => {
    const raw = JSON.stringify({ v: 2, entries: [], extra: "future" });
    const s = fakeStore({ [JOURNAL_KEY]: raw });
    expect(load(s)).toEqual({ state: "newer", version: 2 });
    expect(save(s, { v: 1, entries: [entry("a")] })).toEqual({ saved: false, reason: "newer" });
    expect(s.data.get(JOURNAL_KEY)).toBe(raw);
  });

  it("refuses an invalid import with a named reason and never imports part of a file", () => {
    expect(importJournal("{")).toEqual({ ok: false, reason: "the file is not JSON" });
    expect(importJournal(JSON.stringify({ entries: [] }))).toEqual({ ok: false, reason: "not a journal export" });
    expect(importJournal(JSON.stringify({ view: "journal", schema_version: 9, entries: [] })))
      .toEqual({ ok: false, reason: "written by a newer version; import it there" });
    const bad = { view: "journal", schema_version: 1, entries: [entry("a"), { id: "b" }] };
    expect(importJournal(JSON.stringify(bad))).toEqual({ ok: false, reason: "entry 2: missing field created_at" });
  });

  it("keeps entries in memory on a quota error or above the cap, and says so", async () => {
    const s = fakeStore({}, 10);
    const { result } = renderHook(() => useJournal(s));
    act(() => result.current.newEntry("/x", null, null));
    expect(result.current.doc.entries).toHaveLength(1);
    expect(result.current.note).toBe("not saved on this device: storage is full; export now");
    expect(s.data.has(JOURNAL_KEY)).toBe(false);
    const big: JournalDoc = { v: 1, entries: [entry("a", { notes: "x".repeat(CAP_BYTES) })] };
    expect(save(fakeStore(), big)).toEqual({ saved: false, reason: "cap" });
    expect(save(fakeStore(), { v: 1, entries: [entry("b", { notes: "x".repeat(CAP_BYTES * 0.85) })] }))
      .toEqual({ saved: true, nearCap: true });
  });
});

describe("look counting and export (UI-36, UI-37)", () => {
  it("adds one look per distinct definition hash", async () => {
    const a = await definitionHash({ preset: "7d_14d", facets: ["kind:listing"], q: { long: "PEPE" } });
    const same = await definitionHash({ q: { long: "PEPE" }, facets: ["kind:listing"], preset: "7d_14d" });
    const b = await definitionHash({ preset: "24h_72h" });
    expect(a).toBe(same);
    let doc: JournalDoc = { v: 1, entries: [entry("e")] };
    for (const h of [a, same, b, a]) doc = addLook(doc, "e", { definition_hash: h, at: "t", view: "timeline-study", preregistered: true });
    expect(doc.entries[0].looks.map((l) => l.definition_hash)).toEqual([a, b]);
  });

  it("export then import restores the entries exactly, with their looks, and nothing is sent anywhere", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const doc: JournalDoc = { v: 1, entries: [entry("e", { looks: [{ definition_hash: "h", at: "t", view: "v", preregistered: false }] })] };
    const text = await exportJournal(doc, "2026-12-18T00:00:00Z");
    const parsed = JSON.parse(text);
    expect(parsed.view).toBe("journal");
    expect(parsed.content_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(text).toBe(canonical(parsed));                                   // sorted keys
    const back = importJournal(text);
    expect(back).toEqual({ ok: true, doc });
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });
});

describe("pre-registration (UI-35)", () => {
  const j = (over: Partial<Journal>): Journal => ({ prereg: false, open: null, ...over }) as Journal;
  it("with the switch off nothing is hidden; on, the views wait for a question unless skipped", () => {
    expect(studyAllowed(j({}), false)).toBe(true);
    expect(studyAllowed(j({ prereg: true }), false)).toBe(false);
    expect(studyAllowed(j({ prereg: true, open: entry("e", { question: "  " }) }), false)).toBe(false);
    expect(studyAllowed(j({ prereg: true, open: entry("e", { question: "Do listings move the spread?" }) }), false)).toBe(true);
    expect(studyAllowed(j({ prereg: true }), true)).toBe(true);
  });

  it("the switch is off by default and remembered per device", () => {
    const s = fakeStore();
    const { result, rerender } = renderHook(() => useJournal(s));
    expect(result.current.prereg).toBe(false);
    act(() => result.current.setPrereg(true));
    rerender();
    expect(s.data.get(PREREG_KEY)).toBe("1");
    expect(renderHook(() => useJournal(s)).result.current.prereg).toBe(true);
  });

  it("the tray's user text is exempt from the copy check; its own copy is clean", async () => {
    const s = fakeStore();
    const { result } = renderHook(() => useJournal(s));
    act(() => result.current.newEntry("/x", null, null));
    act(() => result.current.edit({ question: "will ARB outperform? strong signal" }));
    const { container } = render(<JournalTray journal={result.current} viewUrl="/x" asof={null} indexAsOf={null} />);
    fireEvent.click(screen.getByText(/Research journal/));
    await waitFor(() => expect(screen.getByTestId("pt-journal-looks").textContent).toBe("0 definitions viewed for this question"));
    expect(forbiddenIn(container)).toEqual([]);
    const copy = container.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-user-text]").forEach((n) => n.remove());
    expect(copy.textContent ?? "").not.toMatch(/\b(expected|likely|will|signal|edge|abnormal)\b/i);
  });
});
