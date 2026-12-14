import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  BlockFailed, BlockLoading, BlockState, NotLoaded, failureSentence, serverWords,
} from "@/components/pair-trading/shared/BlockState";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";

const timeout = new PairTradingFetchError({ kind: "timeout", path: "/api/pair-trading/pair/activity", timeoutMs: 10_000 },
  "API request timed out after 10000ms: /api/pair-trading/pair/activity");
const http = new PairTradingFetchError({ kind: "http", path: "/api/pair-trading/screen", status: 503, detail: "store busy",
  timeoutMs: 10_000 }, "API request failed: /api/pair-trading/screen -> 503: store busy");
const network = new PairTradingFetchError({ kind: "network", path: "/api/x", detail: "Failed to fetch", timeoutMs: 10_000 },
  "Failed to fetch");
const AT = Date.UTC(2026, 11, 11, 16, 0);

/** Text outside the closed "Technical details" disclosure. */
function visibleText(el: HTMLElement): string {
  const copy = el.cloneNode(true) as HTMLElement;
  copy.querySelectorAll("details").forEach((d) => d.querySelectorAll(":scope > :not(summary)").forEach((n) => n.remove()));
  return copy.textContent ?? "";
}

describe("failure phrases (UI-55)", () => {
  it("phrases each kind in plain words", () => {
    expect(failureSentence("Trading activity", timeout))
      .toBe("Trading activity did not load: the server did not answer within 10 s.");
    expect(failureSentence("The chart", http)).toBe("The chart did not load: the server answered with an error.");
    expect(failureSentence("The chart", network)).toBe("The chart did not load: the server could not be reached.");
    expect(failureSentence("The chart", new Error("x"))).toBe("The chart did not load: the request failed.");
  });

  it("only a 422 with a detail gives the server's own words", () => {
    const refused = new PairTradingFetchError({ kind: "http", path: "/api/x", status: 422, detail: "No bar yet.",
      timeoutMs: 10_000 }, "API request failed: /api/x -> 422: No bar yet.");
    expect(serverWords(refused)).toBe("No bar yet.");
    expect(serverWords(http)).toBeNull();
    expect(serverWords(new Error("API request failed: /x -> 422: words"))).toBeNull();
  });
});

describe("BlockFailed (UI-55, UI-60)", () => {
  it("one note with the UTC time and Retry; the technical text only inside the closed disclosure", () => {
    const retry = vi.fn();
    const { container } = render(<BlockFailed block="Trading activity" error={timeout} at={AT} onRetry={retry}
                                              shownLoadedAt={AT - 60_000} testId="f" />);
    const note = screen.getByTestId("f");
    const shown = visibleText(note);
    expect(shown).toContain("Trading activity did not load: the server did not answer within 10 s.");
    expect(shown).toContain("(2026-12-11 16:00 UTC)");
    expect(shown).toContain("Showing the data loaded at 2026-12-11 15:59 UTC.");
    for (const bad of ["API request", "ms:", "/api/"]) expect(shown).not.toContain(bad);
    const details = container.querySelector("details")!;
    expect(details.open).toBe(false);
    expect(details.querySelector("summary")!.textContent).toBe("Technical details");
    expect(details.textContent).toContain("/api/pair-trading/pair/activity");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("an HTTP failure lists its status and detail in the disclosure", () => {
    render(<BlockFailed block="The chart" error={http} at={AT} testId="f" />);
    const dl = screen.getByTestId("f").querySelector("dl")!.textContent ?? "";
    expect(dl).toContain("503");
    expect(dl).toContain("store busy");
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });
});

describe("BlockLoading (UI-55)", () => {
  afterEach(() => vi.useRealTimers());

  it("shows the skeleton at once and 'Still loading, N s' after 3 s, announced once", () => {
    vi.useFakeTimers();
    render(<BlockLoading block="Trading activity" testId="l" />);
    expect(screen.getByTestId("l").querySelectorAll(".pt-skeleton-line").length).toBe(3);
    expect(screen.getByTestId("l-slow").textContent).toBe("");
    act(() => { vi.advanceTimersByTime(2_900); });
    expect(screen.getByTestId("l-slow").textContent).toBe("");
    act(() => { vi.advanceTimersByTime(1_200); });
    expect(screen.getByTestId("l-slow").textContent).toBe("Still loading, 4 s");
    const live = screen.getByTestId("l").querySelector("[aria-live='polite']")!;
    expect(live.textContent).toBe("Trading activity is still loading.");
    act(() => { vi.advanceTimersByTime(2_000); });
    expect(screen.getByTestId("l-slow").textContent).toBe("Still loading, 6 s");
    expect(live.textContent).toBe("Trading activity is still loading.");
  });
});

describe("BlockState", () => {
  it("keeps the last data under the failure note", () => {
    render(<BlockState block="The pair" loading={false} error={network} failedAt={AT} hasData loadedAt={AT - 1}
                       testId="b"><p data-testid="kept">data</p></BlockState>);
    expect(screen.getByTestId("b-failed").textContent).toContain("could not be reached");
    expect(screen.getByTestId("kept")).toBeTruthy();
  });

  it("a cell shows the short not-loaded mark", () => {
    render(<NotLoaded testId="n" />);
    expect(screen.getByTestId("n").textContent).toBe("not loaded");
    expect(screen.getByTestId("n").className).toBe("pt-not-loaded");
  });
});
