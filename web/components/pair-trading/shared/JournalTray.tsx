"use client";

// Research journal tray (UI spec 8.4; UI-35 to UI-37, UI-52): the open entry's question, notes and outcome (the user's
// own words, marked `data-user-text` so copy checks skip them), the count of definitions viewed, the pre-register
// switch (off by default, remembered per device), export and import. Storage rules live in `journal.ts`; nothing is
// sent to the server.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import {
  EMPTY, PREREG_KEY, addLook, definitionHash, exportJournal, importJournal, load, merge, save,
  type JournalDoc, type JournalEntry, type KeyValueStore,
} from "@/lib/pair-trading/journal";
import { checkText, dataHash, permalink } from "@/lib/pair-trading/permalink";

export interface Journal {
  doc: JournalDoc;
  status: "ok" | "newer" | "invalid";
  note: string | null;
  open: JournalEntry | null;
  prereg: boolean;
  setPrereg: (on: boolean) => void;
  newEntry: (viewUrl: string, asof: string | null, indexAsOf: string | null) => void;
  edit: (patch: Partial<Pick<JournalEntry, "question" | "notes" | "outcome_text" | "content_sha256">>) => void;
  logLook: (definition: unknown, view: string, preregistered: boolean) => Promise<void>;
  replace: (doc: JournalDoc) => void;
}

const memory = (): KeyValueStore => {
  const m = new Map<string, string>();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => { m.set(k, v); } };
};

const NOTE: Readonly<Record<string, string>> = {
  quota: "not saved on this device: storage is full; export now",
  cap: "not saved on this device: the journal reached 2 MB; export now",
  newer: "journal written by a newer version; export it there",
};

export function useJournal(store?: KeyValueStore): Journal {
  const s = useRef<KeyValueStore>(store ?? (typeof window !== "undefined" ? window.localStorage : memory()));
  const [doc, setDoc] = useState<JournalDoc>(EMPTY);
  const [status, setStatus] = useState<Journal["status"]>("ok");
  const [note, setNote] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [prereg, setPreregState] = useState(false);
  useEffect(() => {
    const r = load(s.current);
    if (r.state === "ok") setDoc(r.doc);
    else if (r.state === "newer") { setStatus("newer"); setNote(NOTE.newer); }
    else { setStatus("invalid"); setNote(`the stored journal could not be read: ${r.reason}`); }
    setPreregState(s.current.getItem(PREREG_KEY) === "1");
  }, []);
  const commit = useCallback((next: JournalDoc) => {
    setDoc(next);
    const r = save(s.current, next);
    setNote(r.saved ? (r.nearCap ? "the journal is near 2 MB; export it" : null) : NOTE[r.reason]);
  }, []);
  const current = useRef(doc);
  current.current = doc;
  const open = doc.entries.find((e) => e.id === openId) ?? null;
  return {
    doc, status, note, open, prereg,
    setPrereg: (on) => { setPreregState(on); try { s.current.setItem(PREREG_KEY, on ? "1" : "0"); } catch { /* kept in memory */ } },
    newEntry: (viewUrl, asof, indexAsOf) => {
      const id = `j-${Date.now().toString(36)}-${current.current.entries.length}`;
      const entry: JournalEntry = { id, created_at: new Date().toISOString(), question: "", view_url: viewUrl, asof,
                                    index_as_of: indexAsOf, content_sha256: null, notes: "", outcome_text: "", looks: [] };
      commit({ v: 1, entries: [...current.current.entries, entry] });
      setOpenId(id);
    },
    edit: (patch) => {
      if (!openId) return;
      commit({ v: 1, entries: current.current.entries.map((e) => (e.id === openId ? { ...e, ...patch } : e)) });
    },
    logLook: async (definition, view, preregistered) => {
      if (!openId) return;
      const hash = await definitionHash(definition);
      commit(addLook(current.current, openId, { definition_hash: hash, at: new Date().toISOString(), view, preregistered }));
    },
    replace: (next) => commit(next),
  };
}

const JournalContext = createContext<Journal | null>(null);
export function JournalProvider({ children, store }: { children: ReactNode; store?: KeyValueStore }) {
  const j = useJournal(store);
  return <JournalContext.Provider value={j}>{children}</JournalContext.Provider>;
}
export const useJournalContext = () => useContext(JournalContext);

/** Whether the study views show (UI-35): with pre-registration on they wait for the open entry's question, unless the
 *  user chose to view without it (that look is logged with `preregistered: false`). */
export function studyAllowed(j: Journal | null, skipped: boolean): boolean {
  return !j || !j.prereg || Boolean(j.open?.question.trim()) || skipped;
}

export function JournalTray({ journal, viewUrl, asof, indexAsOf, hashOf = dataHash }: {
  journal: Journal; viewUrl: string; asof: string | null; indexAsOf: string | null;
  /** The export's `content_sha256` for a view URL (UI 8.5); the server computes it. */
  hashOf?: (href: string) => Promise<string>;
}) {
  const [importNote, setImportNote] = useState<string | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  // Record and Check again pin a live view to the same minute (the entry's creation), so an unchanged view gives the
  // same hash whenever either is pressed; a view that names its own `tl_asof` keeps it.
  const record = async () => {
    if (!journal.open) return;
    const link = permalink(journal.open.view_url || viewUrl, new Date(journal.open.created_at));
    journal.edit({ content_sha256: await hashOf(link) });
    setCheck("data hash recorded");
  };
  const checkAgain = async () => {
    const e0 = journal.open;
    if (!e0?.content_sha256) return;
    const link = permalink(e0.view_url || viewUrl, new Date(e0.created_at));
    setCheck(checkText(e0.content_sha256, await hashOf(link), e0.created_at));
  };
  const e = journal.open;
  const looks = e?.looks.length ?? 0;
  const download = useCallback(async () => {
    const text = await exportJournal(journal.doc, new Date().toISOString());
    const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "pair-trading-journal.json";
    a.click();
    URL.revokeObjectURL(url);
  }, [journal.doc]);
  const onImport = async (file: File | undefined) => {
    if (!file) return;
    const r = importJournal(await file.text());
    if (!r.ok) { setImportNote(`Import refused: ${r.reason}.`); return; }
    journal.replace(merge(journal.doc, r.doc));
    setImportNote(`Imported ${r.doc.entries.length} entr${r.doc.entries.length === 1 ? "y" : "ies"}.`);
  };
  const count = useMemo(() => `${looks} definition${looks === 1 ? "" : "s"} viewed for this question`, [looks]);
  return (
    <details className="pt-journal" data-testid="pt-journal">
      <summary>Research journal{e ? " (entry open)" : ""}</summary>
      <p className="pt-meta">Kept on this device only. To move entries between devices, export here and import there.</p>
      {journal.note && <p className="pt-meta" role="status" data-testid="pt-journal-note">{journal.note}</p>}
      <label className="pt-tl-chip">
        <input type="checkbox" checked={journal.prereg} data-testid="pt-journal-prereg"
               onChange={(ev) => journal.setPrereg(ev.target.checked)} /> Pre-register the question first
      </label>
      {journal.status !== "newer" && (
        <button type="button" data-testid="pt-journal-new" onClick={() => journal.newEntry(viewUrl, asof, indexAsOf)}>
          New entry for this view
        </button>
      )}
      {e && (
        <div className="pt-journal__entry" data-testid="pt-journal-entry">
          <label>Question <textarea data-user-text="" data-testid="pt-journal-question" value={e.question}
                                    onChange={(ev) => journal.edit({ question: ev.target.value })} /></label>
          <label>Notes <textarea data-user-text="" value={e.notes} onChange={(ev) => journal.edit({ notes: ev.target.value })} /></label>
          <label>Outcome <textarea data-user-text="" value={e.outcome_text}
                                   onChange={(ev) => journal.edit({ outcome_text: ev.target.value })} /></label>
          <p className="pt-meta" data-testid="pt-journal-looks">{count}</p>
          <button type="button" data-testid="pt-journal-record" onClick={record}>Record the data's hash</button>
          {e.content_sha256 && (
            <button type="button" data-testid="pt-journal-check" onClick={checkAgain}>Check again</button>
          )}
          {check && <span className="pt-meta" role="status" data-testid="pt-journal-check-result">{check}</span>}
        </div>
      )}
      <div className="pt-journal__io">
        <button type="button" data-testid="pt-journal-export" onClick={download}>Export journal</button>
        <label>Import journal <input type="file" accept="application/json" data-testid="pt-journal-import"
                                     onChange={(ev) => onImport(ev.target.files?.[0])} /></label>
        {importNote && <span className="pt-meta" data-testid="pt-journal-import-note">{importNote}</span>}
      </div>
    </details>
  );
}
