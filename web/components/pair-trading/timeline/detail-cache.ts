// Event detail cache (frozen 10.3): a Map by id with least-recently-used eviction past 2,000 entries, and the ids
// the index no longer holds (`missing_ids`), which read "no longer in the index".

export const DETAIL_CACHE_MAX = 2_000;
export const MISSING_PHRASE = "no longer in the index";

export class DetailCache<T> {
  private readonly items = new Map<string, T>();
  private readonly gone = new Set<string>();

  constructor(readonly max = DETAIL_CACHE_MAX) {}

  get size(): number {
    return this.items.size;
  }

  /** The detail, marked as just used. */
  get(id: string): T | undefined {
    const v = this.items.get(id);
    if (v !== undefined) {
      this.items.delete(id);
      this.items.set(id, v);
    }
    return v;
  }

  set(id: string, v: T): void {
    this.items.delete(id);
    this.items.set(id, v);
    this.gone.delete(id);
    while (this.items.size > this.max) this.items.delete(this.items.keys().next().value as string);
  }

  markMissing(ids: Iterable<string>): void {
    for (const id of ids) {
      this.items.delete(id);
      this.gone.add(id);
    }
  }

  isMissing(id: string): boolean {
    return this.gone.has(id);
  }

  /** The ids with neither a detail nor a missing mark, in their given order. */
  unknown(ids: readonly string[]): string[] {
    return ids.filter((id) => !this.items.has(id) && !this.gone.has(id));
  }

  clear(): void {
    this.items.clear();
    this.gone.clear();
  }
}
