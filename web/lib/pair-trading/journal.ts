// Research journal (UI spec 8.4, owner decision QU-4; UI-35 to UI-37, UI-52): client-side only, one localStorage key
// holding `{v: 1, entries}`, JSON export and import. Nothing here talks to the server: entries leave the device only
// through an export the user starts. A newer `v` is never overwritten; an import is all or nothing with a named
// reason; at the 2 MB cap or on `QuotaExceededError` the entries stay in memory for the session and the tray says so.

import { sha256HexSync } from "./sha256";

export const JOURNAL_KEY = "pt.journal";
export const PREREG_KEY = "pt.journal.preregister";
export const JOURNAL_VERSION = 1;
export const CAP_BYTES = 2 * 1024 * 1024;
export const WARN_SHARE = 0.8;

export interface Look {
  definition_hash: string;
  at: string;
  view: string;
  preregistered: boolean;
}

export interface JournalEntry {
  id: string;
  created_at: string;
  question: string;
  view_url: string;
  asof: string | null;
  index_as_of: string | null;
  content_sha256: string | null;
  notes: string;
  outcome_text: string;
  looks: Look[];
}

export interface JournalDoc {
  v: 1;
  entries: JournalEntry[];
}

export type LoadResult =
  | { state: "ok"; doc: JournalDoc }
  | { state: "newer"; version: number }
  | { state: "invalid"; reason: string };

export type SaveResult = { saved: true; nearCap: boolean } | { saved: false; reason: "cap" | "quota" | "newer" };

export interface KeyValueStore {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export const EMPTY: JournalDoc = { v: 1, entries: [] };

const ENTRY_FIELDS: readonly (keyof JournalEntry)[] = [
  "id", "created_at", "question", "view_url", "asof", "index_as_of", "content_sha256", "notes", "outcome_text", "looks",
];

/** Older documents upgraded in order; `v` 0 (entries without `looks`, `outcome_text`, `content_sha256`) becomes 1.
 *  A newer `v` is returned as such and never rewritten. */
export function migrate(doc: unknown): LoadResult {
  if (!doc || typeof doc !== "object" || !("entries" in doc) || !Array.isArray(doc.entries)) {
    return { state: "invalid", reason: "not a journal file" };
  }
  const v = "v" in doc && doc.v !== undefined && doc.v !== null ? Number(doc.v) : 0;
  if (!Number.isInteger(v) || v < 0) return { state: "invalid", reason: "not a journal file" };
  if (v > JOURNAL_VERSION) return { state: "newer", version: v };
  const out: JournalEntry[] = [];
  for (const [i, raw] of doc.entries.entries()) {
    if (!raw || typeof raw !== "object") return { state: "invalid", reason: `entry ${i + 1}: not an object` };
    const e: Record<string, unknown> = v === 0
      ? { content_sha256: null, outcome_text: "", looks: [], index_as_of: null, ...raw } : { ...raw };
    for (const f of ENTRY_FIELDS) {
      if (!(f in e)) return { state: "invalid", reason: `entry ${i + 1}: missing field ${f}` };
    }
    if (!Array.isArray(e.looks)) return { state: "invalid", reason: `entry ${i + 1}: looks is not a list` };
    // Every field checked above; the record now has the entry's shape.
    const entry = e as unknown as JournalEntry;
    out.push(entry);
  }
  return { state: "ok", doc: { v: 1, entries: out } };
}

export function load(store: KeyValueStore): LoadResult {
  const raw = store.getItem(JOURNAL_KEY);
  if (raw === null) return { state: "ok", doc: { ...EMPTY, entries: [] } };
  try {
    return migrate(JSON.parse(raw));
  } catch {
    return { state: "invalid", reason: "the stored journal is not readable JSON" };
  }
}

export const sizeOf = (doc: JournalDoc) => new TextEncoder().encode(JSON.stringify(doc)).length;

/** Write unless the stored copy is newer; above the cap or on a quota error nothing is written and the caller keeps
 *  the entries in memory. */
export function save(store: KeyValueStore, doc: JournalDoc): SaveResult {
  if (load(store).state === "newer") return { saved: false, reason: "newer" };
  const text = JSON.stringify(doc);
  const bytes = new TextEncoder().encode(text).length;
  if (bytes > CAP_BYTES) return { saved: false, reason: "cap" };
  try {
    store.setItem(JOURNAL_KEY, text);
  } catch (err) {
    if (err instanceof DOMException && (err.name === "QuotaExceededError" || err.code === 22)) {
      return { saved: false, reason: "quota" };
    }
    throw err;
  }
  return { saved: true, nearCap: bytes >= WARN_SHARE * CAP_BYTES };
}

/** Canonical JSON (sorted keys) of a cohort or scan definition. */
export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical((value as Record<string, unknown>)[k])}`).join(",")}}`;
  }
  return JSON.stringify(value ?? null);
}

export async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  // crypto.subtle is missing on plain-http pages (not a secure context): use the plain-JS digest there.
  if (typeof crypto === "undefined" || !crypto.subtle) return sha256HexSync(bytes);
  const buf = await crypto.subtle.digest("SHA-256", bytes);
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export const definitionHash = (definition: unknown) => sha256Hex(canonical(definition));

/** One look per distinct definition hash per entry (UI-36): a repeat view adds nothing. */
export function addLook(doc: JournalDoc, entryId: string, look: Look): JournalDoc {
  return {
    ...doc,
    entries: doc.entries.map((e) => (e.id !== entryId || e.looks.some((l) => l.definition_hash === look.definition_hash)
      ? e : { ...e, looks: [...e.looks, look] })),
  };
}

/** The export file: the entries with the frozen manifest's fields, `view: "journal"`, sorted keys, and the SHA-256
 *  of the entries' canonical JSON (UI 8.6). */
export async function exportJournal(doc: JournalDoc, generatedAt: string): Promise<string> {
  const content = canonical(doc.entries);
  return canonical({
    view: "journal", schema_version: JOURNAL_VERSION, generated_at: generatedAt, content_sha256: await sha256Hex(content),
    row_counts: { entries: doc.entries.length, looks: doc.entries.reduce((n, e) => n + e.looks.length, 0) },
    entries: doc.entries,
  });
}

/** An import is all or nothing: the file's entries replace nothing until every one passes; a named reason otherwise. */
export function importJournal(text: string): { ok: true; doc: JournalDoc } | { ok: false; reason: string } {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { ok: false, reason: "the file is not JSON" };
  }
  if (!parsed || typeof parsed !== "object" || !("view" in parsed) || parsed.view !== "journal") {
    return { ok: false, reason: "not a journal export" };
  }
  const r = migrate({ v: "schema_version" in parsed ? parsed.schema_version : undefined,
                      entries: "entries" in parsed ? parsed.entries : undefined });
  if (r.state === "newer") return { ok: false, reason: "written by a newer version; import it there" };
  if (r.state === "invalid") return { ok: false, reason: r.reason };
  return { ok: true, doc: r.doc };
}

/** Imported entries merged by id (an id already here keeps the version with more looks, then the newer one). */
export function merge(doc: JournalDoc, incoming: JournalDoc): JournalDoc {
  const by = new Map(doc.entries.map((e) => [e.id, e]));
  for (const e of incoming.entries) {
    const cur = by.get(e.id);
    if (!cur || e.looks.length > cur.looks.length) by.set(e.id, e);
  }
  return { v: 1, entries: [...by.values()].sort((a, b) => a.created_at.localeCompare(b.created_at)) };
}
