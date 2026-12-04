import { render as testingRender, type RenderOptions } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import { ChartMarkersProvider } from "@/components/chart/ChartMarkersProvider";

const EMPTY_MARKERS = { version: 1, revision: 0, saved_at: null, markers: [] };

function ensureChartMarkersStub() {
  const current = globalThis.fetch as (typeof fetch & { __chartMarkersStub?: boolean }) | undefined;
  if (!current || current.__chartMarkersStub || vi.isMockFunction(current)) return;
  const wrapped = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
    if (url.includes("/api/chart-markers")) {
      return new Response(JSON.stringify(EMPTY_MARKERS), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    return current(input, init);
  }) as typeof fetch & { __chartMarkersStub?: boolean };
  wrapped.__chartMarkersStub = true;
  globalThis.fetch = wrapped;
}

/** Keep the production mutation authority mounted; API failures remain real visible state. */
export function render(ui: ReactNode, options?: RenderOptions) {
  ensureChartMarkersStub();
  return testingRender(ui, { ...options, wrapper: ChartMarkersProvider });
}
