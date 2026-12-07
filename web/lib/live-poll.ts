import type { MutationSignal } from "@/lib/api/freshness";
import type { FreshnessSummaryResponse } from "@/lib/types/freshness";
import type { RefreshStatus } from "@/lib/types/refresh";

/**
 * T43 / S11b: the page's quiet check of the server, every minute while the
 * tab is visible. Pure: no React, and the constructor touches neither
 * `document` nor `window`, so it is safe to build during a server render.
 *
 * One check runs at `start()`, the next `intervalMs` after the previous one
 * SETTLES (a `setTimeout` chain, so two checks never overlap). Each check is
 * aborted after `timeoutMs`. Consecutive failures stretch the wait to
 * `min(intervalMs * 2^n, 300 s)`; a success resets it. A hidden tab cancels
 * the timer and any check in flight; turning visible runs one check at once.
 * An abort from `stop()` or a hidden tab is neither a failure nor a settled
 * check: no snapshot moves.
 *
 * Three snapshots for `useSyncExternalStore`, each the same object until
 * something in it changes:
 *   data   `{tick, dataVersion}`: `tick` rises after every settled check but
 *          the first (the baseline); `dataVersion` rises when the worker's
 *          `running`, `last_tick_started` or `last_tick_finished` differ from
 *          the previous success, and on every success while it is not running.
 *   status `{phase, failures, lastGood}`: the last status and its server instant.
 *   clock  `{nowMs}`: the server clock, `lastGood.serverMs` plus the monotonic
 *          time since that answer; null until an answer carried a usable clock.
 */

export const POLL_INTERVAL_MS = 60_000;
export const FAST_POLL_INTERVAL_MS = 1_500;
export const CHECK_TIMEOUT_MS = 10_000;
export const MAX_WAIT_MS = 300_000;
export const CLOCK_TICK_MS = 30_000;

export interface LiveData {
  tick: number;
  dataVersion: number;
}

export type LivePhase = "waiting" | "ok" | "failed";

export interface LastGood {
  status: RefreshStatus;
  /** The server's instant for that answer, or null if it never sent a usable one. */
  serverMs: number | null;
}

export interface LiveStatus {
  phase: LivePhase;
  failures: number;
  lastGood: LastGood | null;
}

export interface LiveClock {
  nowMs: number | null;
}

export interface LivePollerOptions {
  fetchStatus: (signal: AbortSignal) => Promise<RefreshStatus>;
  intervalMs?: number;
  timeoutMs?: number;
  mono?: () => number;
}

export interface FreshnessState {
  phase: LivePhase;
  failures: number;
  summary: FreshnessSummaryResponse | null;
  serverMs: number | null;
}

export interface FreshnessPollerOptions {
  fetchSummary: (signal: AbortSignal) => Promise<FreshnessSummaryResponse>;
  intervalMs?: number;
  fastIntervalMs?: number;
  timeoutMs?: number;
  mono?: () => number;
}

interface InFlight {
  controller: AbortController;
  timeoutId: ReturnType<typeof setTimeout>;
  source: "idle" | "fast";
}

function parseInstant(value: string | null | undefined): number | null {
  if (!value) return null;
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : null;
}

function defaultMono(): number {
  return performance.now();
}

export function summaryToRefreshStatus(summary: FreshnessSummaryResponse, domain: string | null = "screener"): RefreshStatus {
  const dom = domain ? summary.domains[domain] : undefined;
  const hasDomain = dom !== undefined;
  return {
    running: summary.supervisor.running,
    disabled_reason: summary.supervisor.disabled_reason,
    interval_seconds: 900,
    last_tick_started: summary.supervisor.last_heartbeat_utc,
    last_tick_finished: hasDomain ? (dom.last_refresh_utc ?? null) : summary.supervisor.last_refresh_utc,
    last_tick_ok: summary.degraded_count === 0 && summary.unavailable_count === 0 ? 1 : 0,
    last_tick_failed: summary.unavailable_count,
    next_tick_at: hasDomain ? (dom.next_refresh_utc ?? null) : summary.supervisor.next_refresh_utc,
    queue_depth: summary.in_flight_datasets.length,
    backoff_seconds: 0,
    server_time: summary.server_time,
  };
}

export class LivePoller {
  private readonly fetchStatus: LivePollerOptions["fetchStatus"];
  private readonly intervalMs: number;
  private readonly timeoutMs: number;
  private readonly mono: () => number;

  private running = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private clockTimer: ReturnType<typeof setInterval> | null = null;
  private inflight: Omit<InFlight, "source"> | null = null;
  private settled = 0;
  private sync: { serverMs: number; monoMs: number } | null = null;
  private listeners = new Set<() => void>();

  private data: LiveData = { tick: 0, dataVersion: 0 };
  private status: LiveStatus = { phase: "waiting", failures: 0, lastGood: null };
  private clock: LiveClock = { nowMs: null };

  constructor(options: LivePollerOptions) {
    this.fetchStatus = options.fetchStatus;
    this.intervalMs = options.intervalMs ?? POLL_INTERVAL_MS;
    this.timeoutMs = options.timeoutMs ?? CHECK_TIMEOUT_MS;
    this.mono = options.mono ?? defaultMono;
  }

  // ---- store surface (arrow properties: stable, safe to pass around) ------

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getData = (): LiveData => this.data;
  getStatus = (): LiveStatus => this.status;
  getClock = (): LiveClock => this.clock;

  /** The server clock now, or null before any answer carried one. */
  serverNowMs(): number | null {
    if (!this.sync) return null;
    return this.sync.serverMs + (this.mono() - this.sync.monoMs);
  }

  // ---- lifecycle ------------------------------------------------------------

  /** Idempotent, and restartable after `stop()` (StrictMode runs effects twice). */
  start(): void {
    if (this.running) return;
    this.running = true;
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", this.onVisibility);
    }
    if (this.isVisible()) this.resume();
  }

  stop(): void {
    if (!this.running) return;
    this.running = false;
    if (typeof document !== "undefined") {
      document.removeEventListener("visibilitychange", this.onVisibility);
    }
    this.pause();
  }

  /** Run a check now unless one is in flight; the pending timer, if any, is replaced. */
  checkNow(): void {
    if (!this.running || !this.isVisible() || this.inflight) return;
    this.clearTimer();
    void this.runCheck();
  }

  // ---- internals ------------------------------------------------------------

  private isVisible(): boolean {
    return typeof document === "undefined" || document.visibilityState !== "hidden";
  }

  private onVisibility = (): void => {
    if (!this.running) return;
    if (this.isVisible()) this.resume();
    else this.pause();
  };

  private resume(): void {
    this.refreshClock();
    if (this.clockTimer === null) {
      this.clockTimer = setInterval(() => this.refreshClock(), CLOCK_TICK_MS);
    }
    this.checkNow();
  }

  /** Cancel the timer, the clock ticker and any check in flight; no snapshot moves. */
  private pause(): void {
    this.clearTimer();
    if (this.clockTimer !== null) {
      clearInterval(this.clockTimer);
      this.clockTimer = null;
    }
    const inflight = this.inflight;
    if (inflight) {
      this.inflight = null;
      clearTimeout(inflight.timeoutId);
      inflight.controller.abort();
    }
  }

  private clearTimer(): void {
    if (this.timer !== null) {
      clearTimeout(this.timer);
      this.timer = null;
    }
  }

  private schedule(delayMs: number): void {
    this.clearTimer();
    this.timer = setTimeout(() => {
      this.timer = null;
      void this.runCheck();
    }, delayMs);
  }

  private async runCheck(): Promise<void> {
    if (this.inflight) return;
    const controller = new AbortController();
    let timedOut = false;
    const timeoutId = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);
    const token = { controller, timeoutId };
    this.inflight = token;

    let result: RefreshStatus | null = null;
    try {
      // Raced against the abort, so a fetch that ignores its signal still
      // settles at the timeout instead of blocking every later check.
      result = await new Promise<RefreshStatus>((resolve, reject) => {
        controller.signal.addEventListener("abort", () => reject(new Error("aborted")), { once: true });
        this.fetchStatus(controller.signal).then(resolve, reject);
      });
    } catch {
      result = null;
    }

    // Cancelled by stop() or a hidden tab: not a failure, not a settled check.
    if (this.inflight !== token) return;
    this.inflight = null;
    clearTimeout(timeoutId);

    if (result !== null && !timedOut) this.onSuccess(result);
    else this.onFailure();

    this.settled += 1;
    if (this.settled > 1) {
      this.data = { ...this.data, tick: this.data.tick + 1 };
    }
    this.emit();

    const failures = this.status.failures;
    this.schedule(failures > 0 ? Math.min(this.intervalMs * 2 ** failures, MAX_WAIT_MS) : this.intervalMs);
  }

  private onSuccess(next: RefreshStatus): void {
    const prev = this.status.lastGood;
    const serverMs = parseInstant(next.server_time);
    if (serverMs !== null) this.sync = { serverMs, monoMs: this.mono() };

    // The first settled check is the baseline: whatever the page fetched at
    // mount is already current, so nothing refetches for it.
    if (this.settled > 0) {
      const changed =
        prev === null ||
        prev.status.running !== next.running ||
        prev.status.last_tick_started !== next.last_tick_started ||
        prev.status.last_tick_finished !== next.last_tick_finished;
      if (changed || !next.running) {
        this.data = { ...this.data, dataVersion: this.data.dataVersion + 1 };
      }
    }

    this.status = {
      phase: "ok",
      failures: 0,
      lastGood: { status: next, serverMs: serverMs ?? prev?.serverMs ?? null },
    };
    this.refreshClock(false);
  }

  private onFailure(): void {
    this.status = { phase: "failed", failures: this.status.failures + 1, lastGood: this.status.lastGood };
  }

  private refreshClock(notify = true): void {
    const nowMs = this.serverNowMs();
    if (nowMs === this.clock.nowMs) return;
    this.clock = { nowMs };
    if (notify) this.emit();
  }

  private emit(): void {
    for (const listener of [...this.listeners]) listener();
  }
}

/**
 * RFC-004 root freshness poller:
 * - Keeps `tick` strictly on the `60_000 ms` idle poll loop (preserving
 *   `ScreenerBoard`, `DrillDownView`, `ChartMarkersProvider`, `live-refresh.spec.ts`,
 *   and `chart-comparison.spec.ts`).
 * - Runs a separate `1_500 ms` fast-poll timer ONLY while `in_flight === true`
 *   or after `notifyMutation(headers)` observes in-flight/revision work.
 * - Increments `dataVersion` ONLY when `freshness_revision` advances or
 *   `in_flight` transitions `true -> false`.
 */
export class FreshnessPoller {
  private readonly fetchSummary: FreshnessPollerOptions["fetchSummary"];
  private readonly intervalMs: number;
  private readonly fastIntervalMs: number;
  private readonly timeoutMs: number;
  private readonly mono: () => number;

  private running = false;
  private idleTimer: ReturnType<typeof setTimeout> | null = null;
  private fastTimer: ReturnType<typeof setTimeout> | null = null;
  private clockTimer: ReturnType<typeof setInterval> | null = null;
  private inflight: InFlight | null = null;

  private idleSettled = 0;
  private hasBaseline = false;
  private lastRevision: number | null = null;
  private lastInFlight = false;
  private sawInFlight = false;
  private mutationPending = false;
  private sync: { serverMs: number; monoMs: number } | null = null;
  private listeners = new Set<() => void>();

  private data: LiveData = { tick: 0, dataVersion: 0 };
  private status: LiveStatus = { phase: "waiting", failures: 0, lastGood: null };
  private state: FreshnessState = { phase: "waiting", failures: 0, summary: null, serverMs: null };
  private clock: LiveClock = { nowMs: null };

  constructor(options: FreshnessPollerOptions) {
    this.fetchSummary = options.fetchSummary;
    this.intervalMs = options.intervalMs ?? POLL_INTERVAL_MS;
    this.fastIntervalMs = options.fastIntervalMs ?? FAST_POLL_INTERVAL_MS;
    this.timeoutMs = options.timeoutMs ?? CHECK_TIMEOUT_MS;
    this.mono = options.mono ?? defaultMono;
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getData = (): LiveData => this.data;
  getStatus = (): LiveStatus => this.status;
  getState = (): FreshnessState => this.state;
  getClock = (): LiveClock => this.clock;

  serverNowMs(): number | null {
    if (!this.sync) return null;
    return this.sync.serverMs + (this.mono() - this.sync.monoMs);
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", this.onVisibility);
    }
    if (this.isVisible()) this.resume();
  }

  stop(): void {
    if (!this.running) return;
    this.running = false;
    if (typeof document !== "undefined") {
      document.removeEventListener("visibilitychange", this.onVisibility);
    }
    this.pause();
  }

  /** Trigger an idle check immediately (cancels pending idle timer). */
  checkNow(): void {
    if (!this.running || !this.isVisible() || this.inflight) return;
    this.clearIdleTimer();
    void this.runCheck("idle");
  }

  /**
   * Called after mutations or manual retries. Uses `X-Freshness-Revision` and
   * `X-Freshness-In-Flight` headers to trigger fast `1_500 ms` polling without
   * ever touching the `60_000 ms` `tick` cadence.
   */
  notifyMutation = (signal?: MutationSignal): void => {
    const rev = signal?.revision ?? null;
    const headerInFlight = signal?.inFlight ?? null;
    const revAhead = rev !== null && (this.lastRevision === null || rev > this.lastRevision);
    if (headerInFlight === true) {
      this.sawInFlight = true;
    }
    if (!this.running || !this.isVisible()) return;
    if (headerInFlight === true || revAhead || (rev === null && headerInFlight === null)) {
      this.mutationPending = true;
      if (headerInFlight === false && revAhead) {
        // Mutation already completed synchronously on the server; fetch summary once fast.
        if (!this.inflight) {
          this.clearFastTimer();
          void this.runCheck("fast");
        }
        return;
      }
      this.scheduleFast(this.fastIntervalMs);
    }
  };

  // ---- internals ------------------------------------------------------------

  private isVisible(): boolean {
    return typeof document === "undefined" || document.visibilityState !== "hidden";
  }

  private onVisibility = (): void => {
    if (!this.running) return;
    if (this.isVisible()) this.resume();
    else this.pause();
  };

  private resume(): void {
    this.refreshClock();
    if (this.clockTimer === null) {
      this.clockTimer = setInterval(() => this.refreshClock(), CLOCK_TICK_MS);
    }
    this.checkNow();
  }

  private pause(): void {
    this.clearIdleTimer();
    this.clearFastTimer();
    if (this.clockTimer !== null) {
      clearInterval(this.clockTimer);
      this.clockTimer = null;
    }
    const inflight = this.inflight;
    if (inflight) {
      this.inflight = null;
      clearTimeout(inflight.timeoutId);
      inflight.controller.abort();
    }
  }

  private clearIdleTimer(): void {
    if (this.idleTimer !== null) {
      clearTimeout(this.idleTimer);
      this.idleTimer = null;
    }
  }

  private clearFastTimer(): void {
    if (this.fastTimer !== null) {
      clearTimeout(this.fastTimer);
      this.fastTimer = null;
    }
  }

  private scheduleIdle(delayMs: number): void {
    this.clearIdleTimer();
    this.idleTimer = setTimeout(() => {
      this.idleTimer = null;
      void this.runCheck("idle");
    }, delayMs);
  }

  private scheduleFast(delayMs: number): void {
    if (!this.running || !this.isVisible()) return;
    if (this.fastTimer !== null) return;
    this.fastTimer = setTimeout(() => {
      this.fastTimer = null;
      void this.runCheck("fast");
    }, delayMs);
  }

  private async runCheck(source: "idle" | "fast"): Promise<void> {
    if (!this.running || !this.isVisible()) return;
    if (this.inflight) {
      if (source === "fast" && (this.lastInFlight || this.sawInFlight || this.mutationPending)) {
        this.scheduleFast(this.fastIntervalMs);
      }
      return;
    }

    const controller = new AbortController();
    let timedOut = false;
    const timeoutId = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);
    const token: InFlight = { controller, timeoutId, source };
    this.inflight = token;

    let result: FreshnessSummaryResponse | null = null;
    try {
      result = await new Promise<FreshnessSummaryResponse>((resolve, reject) => {
        controller.signal.addEventListener("abort", () => reject(new Error("aborted")), { once: true });
        this.fetchSummary(controller.signal).then(resolve, reject);
      });
    } catch {
      result = null;
    }

    if (this.inflight !== token) return;
    this.inflight = null;
    clearTimeout(timeoutId);

    if (result !== null && !timedOut) {
      this.onSuccess(result);
    } else {
      this.onFailure();
    }

    if (source === "idle") {
      this.idleSettled += 1;
      if (this.idleSettled > 1) {
        this.data = { ...this.data, tick: this.data.tick + 1 };
      }
      const failures = this.state.failures;
      this.scheduleIdle(failures > 0 ? Math.min(this.intervalMs * 2 ** failures, MAX_WAIT_MS) : this.intervalMs);
    }

    // Fast-poll ONLY while `in_flight === true` or a mutation was signaled and has not settled yet.
    if (result !== null && !timedOut && (result.in_flight || this.mutationPending)) {
      this.scheduleFast(this.fastIntervalMs);
    } else if (result === null || timedOut) {
      this.mutationPending = false;
      this.sawInFlight = false;
      this.clearFastTimer();
    }

    this.emit();
  }

  private onSuccess(next: FreshnessSummaryResponse): void {
    const prevSummary = this.state.summary;
    const prevServerMs = this.state.serverMs;
    const serverMs = parseInstant(next.server_time);
    if (serverMs !== null) this.sync = { serverMs, monoMs: this.mono() };

    if (!this.hasBaseline) {
      this.hasBaseline = true;
      this.lastRevision = next.freshness_revision;
      this.lastInFlight = next.in_flight;
      if (!next.in_flight) {
        this.mutationPending = false;
        this.sawInFlight = false;
      }
    } else {
      const revisionAdvanced = this.lastRevision !== null && next.freshness_revision > this.lastRevision;
      const inFlightCompleted = (this.lastInFlight || this.sawInFlight) && !next.in_flight;
      if (revisionAdvanced || inFlightCompleted) {
        this.data = { ...this.data, dataVersion: this.data.dataVersion + 1 };
      }
      this.lastRevision = next.freshness_revision;
      this.lastInFlight = next.in_flight;
      if (!next.in_flight) {
        this.mutationPending = false;
        this.sawInFlight = false;
      }
    }

    const effServerMs = serverMs ?? prevServerMs ?? (prevSummary ? parseInstant(prevSummary.server_time) : null);
    this.state = {
      phase: "ok",
      failures: 0,
      summary: next,
      serverMs: effServerMs,
    };
    this.status = {
      phase: "ok",
      failures: 0,
      lastGood: {
        status: summaryToRefreshStatus(next),
        serverMs: effServerMs,
      },
    };
    this.refreshClock(false);
  }

  private onFailure(): void {
    const failures = this.state.failures + 1;
    this.state = {
      phase: "failed",
      failures,
      summary: this.state.summary,
      serverMs: this.state.serverMs,
    };
    this.status = {
      phase: "failed",
      failures,
      lastGood: this.status.lastGood,
    };
  }

  private refreshClock(notify = true): void {
    const nowMs = this.serverNowMs();
    if (nowMs === this.clock.nowMs) return;
    this.clock = { nowMs };
    if (notify) this.emit();
  }

  private emit(): void {
    for (const listener of [...this.listeners]) listener();
  }
}
