import {
  test as base,
  expect,
  type BrowserContext,
  type Locator,
  type Page,
} from "@playwright/test";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

export const DEFAULT_E2E_EPOCH = "2026-11-27T17:30:00.000Z";
const HYDRATION_RE =
  /hydration|did not match|Text content does not match|Hydration failed|server-rendered HTML/i;

export interface ExpectedHttpError {
  url: RegExp;
  status: number;
}

export interface AllowExpectedErrors {
  console?: RegExp[];
  http?: ExpectedHttpError[];
  reason: string;
}

export interface BaseHookOptions {
  palette?: "paper" | "dusk";
  quantMode?: boolean;
  allowExpectedErrors?: AllowExpectedErrors | null;
}

export interface BaseHookHandle {
  verifyAndCleanup: () => Promise<void>;
}

const installedPages = new WeakSet<Page>();
const routedContexts = new WeakMap<BrowserContext, string[]>();
const activeHandlesByTest = new WeakMap<object, BaseHookHandle[]>();
let currentTestHandles: BaseHookHandle[] | null = null;

function shouldInstallClock(): boolean {
  if (process.env.E2E_FORCE_BROWSER_CLOCK === "1") return true;
  if (process.env.CYCLE_E2E_ROOT) return false;
  // In E-1 PR 1, collector_status_e2e.py still seeds with real datetime.now(UTC);
  // PR 2 freezes non-cycle B2_E2E with time-machine and enables browser clock for B2_E2E too.
  if (process.env.B2_E2E === "1") return false;
  return true;
}

export function resolveBrowserEpoch(): string {
  const cacheRoot = process.env.E2E_CACHE_ROOT;
  if (cacheRoot) {
    const clockPath = path.join(cacheRoot, "clock.json");
    if (existsSync(clockPath)) {
      try {
        const parsed = JSON.parse(readFileSync(clockPath, "utf8")) as { epoch?: string };
        if (typeof parsed.epoch === "string" && parsed.epoch.length > 0) {
          return parsed.epoch;
        }
      } catch {
        // Fall through to E2E_EPOCH when clock.json is malformed or mid-write.
      }
    }
  }
  return process.env.E2E_EPOCH || DEFAULT_E2E_EPOCH;
}

function validateAllowlist(allow?: AllowExpectedErrors | null): AllowExpectedErrors | null {
  if (!allow) return null;
  if (typeof allow.reason !== "string" || allow.reason.trim().length === 0) {
    throw new Error("allowExpectedErrors requires a non-empty reason");
  }
  return allow;
}

function isAllowedConsole(text: string, allow: AllowExpectedErrors | null): boolean {
  return Boolean(allow?.console?.some((pattern) => pattern.test(text)));
}

function isAllowedHttp(url: string, status: number, allow: AllowExpectedErrors | null): boolean {
  return Boolean(allow?.http?.some((entry) => entry.status === status && entry.url.test(url)));
}

function isAllowedResourceConsoleError(
  text: string,
  locationUrl: string,
  allow: AllowExpectedErrors | null,
): boolean {
  if (!allow?.http?.length) return false;
  const match = /Failed to load resource: the server responded with a status of (\d{3})\b/.exec(text);
  if (!match) return false;
  const status = Number(match[1]);
  return allow.http.some(
    (entry) => entry.status === status && (locationUrl ? entry.url.test(locationUrl) : true),
  );
}

/**
 * Moves the pointer across the page in realistic steps, rests 100 ms, and does not click.
 * Use for hover-only assertions (e.g. row/legend spotlight) where clicking would mutate state.
 */
export async function humanHover(page: Page, locator: Locator): Promise<void> {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) {
    throw new Error("humanHover target has no bounding box");
  }
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  await page.mouse.move(cx, cy, { steps: 10 });
  await page.waitForTimeout(100);
}

/**
 * Moves the pointer across the page in realistic steps, rests 100 ms, then clicks.
 * Catches pointer-leave / hover-menu bugs that Playwright's instant teleport `.click()` hides.
 */
export async function humanClick(page: Page, locator: Locator): Promise<void> {
  await humanHover(page, locator);
  const box = await locator.boundingBox();
  if (!box) {
    throw new Error("humanClick target lost bounding box after hover");
  }
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.up();
}

function patchHumanClickAll(page: Page): void {
  if (process.env.E2E_HUMAN_CLICK_ALL !== "1") return;
  const origClick = page.click.bind(page);
  page.click = (async (selector: string, options?: Parameters<Page["click"]>[1]) => {
    if (options?.force || options?.trial) {
      return origClick(selector, options);
    }
    await humanClick(page, page.locator(selector).first());
  }) as Page["click"];
}

/**
 * Installs all shared E2E hooks on `page` (mode-aware frozen browser clock, loopback-only network
 * guard, pre-navigation palette/Quant Mode storage, and strict runtime error listeners) before
 * any navigation. Safe to call on manually created pages/contexts (`browser.newContext()`).
 */
export async function installBaseHooks(
  page: Page,
  options: BaseHookOptions = {},
): Promise<BaseHookHandle> {
  if (installedPages.has(page)) {
    return { verifyAndCleanup: async () => undefined };
  }
  installedPages.add(page);

  const allow = validateAllowlist(options.allowExpectedErrors);
  const palette = options.palette ?? "paper";
  const quantMode = options.quantMode;
  const context = page.context();

  let external = routedContexts.get(context);
  const ownsContextRoute = !external;
  if (!external) {
    external = [];
    routedContexts.set(context, external);
    await context.route("**/*", (route) => {
      const rawUrl = route.request().url();
      let parsed: URL;
      try {
        parsed = new URL(rawUrl);
      } catch {
        return route.continue();
      }
      if (
        parsed.protocol === "data:" ||
        parsed.protocol === "blob:" ||
        parsed.protocol === "about:" ||
        ["localhost", "127.0.0.1", "[::1]"].includes(parsed.hostname)
      ) {
        return route.continue();
      }
      external!.push(parsed.href);
      return route.abort("blockedbyclient");
    });
  }

  await page.addInitScript(
    ({ p, q }: { p: string; q: boolean | undefined }) => {
      try {
        if (!window.localStorage.getItem("justowling.palette")) {
          window.localStorage.setItem("justowling.palette", p);
        }
        if (typeof q === "boolean") {
          window.localStorage.setItem("pt.quantMode", q ? "true" : "false");
        }
      } catch {
        // Ignore storage restrictions on opaque origins (about:blank, data:).
      }
    },
    { p: palette, q: quantMode },
  );

  if (shouldInstallClock()) {
    await page.clock.install({ time: new Date(resolveBrowserEpoch()) });
  }

  patchHumanClickAll(page);

  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const hydrationErrors: string[] = [];
  const httpErrors: string[] = [];

  page.on("pageerror", (err) => {
    const text = err.stack || err.message || String(err);
    if (!isAllowedConsole(text, allow)) {
      pageErrors.push(text);
    }
  });

  page.on("console", (msg) => {
    const text = msg.text();
    if (msg.type() === "error") {
      if (
        !isAllowedConsole(text, allow) &&
        !isAllowedResourceConsoleError(text, msg.location().url, allow)
      ) {
        consoleErrors.push(text);
      }
      return;
    }
    if (HYDRATION_RE.test(text) && !isAllowedConsole(text, allow)) {
      hydrationErrors.push(text);
    }
  });

  page.on("response", (res) => {
    const status = res.status();
    if (status >= 400 && !isAllowedHttp(res.url(), status, allow)) {
      httpErrors.push(`${status} ${res.url()}`);
    }
  });

  let verified = false;
  const handle: BaseHookHandle = {
    verifyAndCleanup: async () => {
      if (verified) return;
      verified = true;
      if (ownsContextRoute) {
        try {
          await context.unrouteAll({ behavior: "wait" });
        } catch {
          // Context may already be closed by the test's own finally block.
        }
      }
      expect(external, "browser attempted a non-loopback resource").toEqual([]);
      expect(pageErrors, "uncaught pageerror(s)").toEqual([]);
      expect(consoleErrors, "unexpected console.error(s)").toEqual([]);
      expect(hydrationErrors, "React/Next hydration mismatch(es)").toEqual([]);
      expect(httpErrors, "unexpected HTTP >= 400 response(s)").toEqual([]);
    },
  };

  if (currentTestHandles) {
    currentTestHandles.push(handle);
  }
  return handle;
}

export const test = base.extend<{
  palette: "paper" | "dusk";
  quantMode: boolean | undefined;
  allowExpectedErrors: AllowExpectedErrors | null;
  testBase: void;
}>({
  palette: ["paper", { option: true }],
  quantMode: [undefined, { option: true }],
  allowExpectedErrors: [null, { option: true }],
  testBase: [
    async ({ page, palette, quantMode, allowExpectedErrors }, use, testInfo) => {
      const handles: BaseHookHandle[] = [];
      activeHandlesByTest.set(testInfo, handles);
      currentTestHandles = handles;
      await installBaseHooks(page, { palette, quantMode, allowExpectedErrors });
      let testError: unknown = null;
      try {
        await use();
      } catch (err) {
        testError = err;
        throw err;
      } finally {
        currentTestHandles = null;
        const cleanupErrors: unknown[] = [];
        for (const h of handles) {
          try {
            await h.verifyAndCleanup();
          } catch (err) {
            cleanupErrors.push(err);
          }
        }
        const cacheRoot = process.env.E2E_CACHE_ROOT;
        if (cacheRoot) {
          const attemptsPath = path.join(cacheRoot, "attempts.jsonl");
          if (existsSync(attemptsPath)) {
            try {
              expect(
                readFileSync(attemptsPath, "utf8").trim(),
                "forbidden provider attempts (not synthetic SDK accounting)",
              ).toBe("");
            } catch (err) {
              cleanupErrors.push(err);
            }
          }
        }
        if (!testError && cleanupErrors.length > 0) {
          throw cleanupErrors[0];
        }
      }
    },
    { auto: true },
  ],
});

export { expect };
