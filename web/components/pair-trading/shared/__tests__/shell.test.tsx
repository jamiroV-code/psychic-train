// Shell behaviour of PT-UI-1: view tabs (UI-61), Quant Mode (UI-45, P1-4), keymap, key list and palette (UI-8), the
// selection bar's swap and edges (UI-2), and the section status load order (UI spec 5.3).
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Suspense, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { SectionNav } from "@/components/pair-trading/SectionNav";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { QuantModeToggle } from "@/components/pair-trading/shared/QuantModeToggle";
import { SectionKeys } from "@/components/pair-trading/shared/SectionKeys";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { sectionResponse, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import { QUANT_MODE_ATTR, QUANT_MODE_BOOT_SCRIPT, QUANT_MODE_KEY } from "@/lib/pair-trading/quant-mode";
import type { UniverseResponse } from "@/lib/types/pair-trading/universe";

const nav = vi.hoisted(() => ({ query: "", path: "/pair-trading", push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => nav.path,
  useRouter: () => ({ push: nav.push, replace: nav.replace }),
}));

const html = document.documentElement;
const key = (k: string, init: KeyboardEventInit = {}, target: Element = document.body) =>
  fireEvent.keyDown(target, { key: k, ...init });

beforeEach(() => {
  nav.query = "";
  nav.path = "/pair-trading";
  nav.push.mockReset();
  nav.replace.mockReset();
  localStorage.clear();
  html.removeAttribute(QUANT_MODE_ATTR);
});
afterEach(() => html.removeAttribute(QUANT_MODE_ATTR));

describe("SectionNav tabs (UI-61)", () => {
  it("names Screen, Pair, Timeline; marks the current tab; keeps the query with tl_asof", () => {
    nav.path = "/pair-trading/pair";
    nav.query = "long=ARB&short=OP&tl_asof=2026-12-11T16:00:00Z";
    render(<SectionNav />);
    const tabs = screen.getByTestId("pt-section-nav");
    expect(tabs.className).toBe("pt-viewtabs");
    const links = within(tabs).getAllByRole("link");
    expect(links.map((a) => a.textContent)).toEqual(["Screen", "Pair", "Timeline"]);
    expect(links.map((a) => a.getAttribute("aria-current"))).toEqual([null, "page", null]);
    expect(links[2].getAttribute("href")).toBe("/pair-trading/timeline?long=ARB&short=OP&tl_asof=2026-12-11T16:00:00Z");
  });
});

describe("Quant Mode (UI-45, P1-4)", () => {
  it("the boot script applies the stored choice to <html> before the section renders", () => {
    localStorage.setItem(QUANT_MODE_KEY, "true");
    new Function(QUANT_MODE_BOOT_SCRIPT)();
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("true");
    localStorage.setItem(QUANT_MODE_KEY, "nonsense");
    new Function(QUANT_MODE_BOOT_SCRIPT)();
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("false");
  });

  it("the pill states the mode with aria-pressed, persists it, and the attribute goes when the section unmounts", () => {
    const { unmount } = render(<QuantModeToggle />);
    const pill = screen.getByRole("button", { name: "Quant mode" });
    expect(pill.getAttribute("aria-pressed")).toBe("false");
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("false");
    fireEvent.click(pill);
    expect(pill.getAttribute("aria-pressed")).toBe("true");
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("true");
    expect(localStorage.getItem(QUANT_MODE_KEY)).toBe("true");
    unmount();
    expect(html.hasAttribute(QUANT_MODE_ATTR)).toBe(false);
    expect(localStorage.getItem(QUANT_MODE_KEY)).toBe("true");
  });

  it("a client navigation into the section applies the stored mode", () => {
    localStorage.setItem(QUANT_MODE_KEY, "true");
    render(<QuantModeToggle />);
    expect(screen.getByRole("button", { name: "Quant mode" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("folds the FreshnessStrip's help lines, and in Quant Mode every line but the bar, behind a count button", () => {
    render(
      <main className="pt-section" data-testid="sec">
        <section data-testid="freshness-strip">
          <div className="freshness-strip__bar">ok</div>
          <p className="freshness-strip__failed" role="alert">schema drift</p>
          <div className="freshness-strip__items"><span className="freshness-strip__item">a</span>
            <span className="freshness-strip__item">b</span></div>
          <p className="freshness-strip__help">help</p>
        </section>
        <QuantModeToggle />
      </main>,
    );
    expect(screen.getByTestId("pt-qm-fold").textContent).toBe("Freshness lines (1)");     // the help line only
    fireEvent.click(screen.getByRole("button", { name: "Quant mode" }));
    const fold = screen.getByTestId("pt-qm-fold");
    expect(fold.textContent).toBe("Freshness lines (3)");
    expect(fold.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(fold);
    expect(screen.getByTestId("sec").dataset.qmStrip).toBe("open");
    expect(screen.getByRole("alert").textContent).toBe("schema drift");
  });
});

function Shell({ fetchData = () => Promise.resolve(universeResponse()), children }: {
  fetchData?: () => Promise<UniverseResponse>; children?: ReactNode;
}) {
  return (
    <UniverseProvider fetchData={fetchData}>
      <SectionKeys>
        <QuantModeToggle />
        <input aria-label="search" />
        <Suspense fallback={null}><SelectionBar /></Suspense>
        {children}
      </SectionKeys>
    </UniverseProvider>
  );
}

describe("keymap, key list and palette (UI-8)", () => {
  it("q toggles Quant Mode; single keys are off in a text field", async () => {
    render(<Shell />);
    key("q");
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("true");
    key("q", {}, screen.getByRole("textbox", { name: "search" }));
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("true");
  });

  it("g s / g p / g t go to the views with the query kept", () => {
    window.history.replaceState(null, "", "/pair-trading?long=ARB&tl_asof=2026-12-11T16:00:00Z");
    render(<Shell />);
    key("g");
    key("p");
    expect(nav.push).toHaveBeenCalledWith("/pair-trading/pair?long=ARB&tl_asof=2026-12-11T16:00:00Z");
    key("g");
    key("t");
    expect(nav.push).toHaveBeenLastCalledWith("/pair-trading/timeline?long=ARB&tl_asof=2026-12-11T16:00:00Z");
    window.history.replaceState(null, "", "/");
  });

  it("? lists only registered keys, with the single-key switch; turning it off stops single keys", async () => {
    nav.query = "long=SHIB";
    render(<Shell />);
    await screen.findByTestId("pt-long-leg");
    key("?", { shiftKey: true });
    const list = await screen.findByTestId("pt-key-list");
    const keys = [...within(list).getByTestId("pt-key-table").querySelectorAll("kbd")].map((k) => k.textContent);
    expect(keys).toEqual(expect.arrayContaining(["g s", "g p", "g t", "q", "?", "x"]));
    expect(keys.some((k) => k === "Ctrl+K" || k === "⌘K")).toBe(true);
    for (const absent of ["j", "e", "/", "1"]) expect(keys).not.toContain(absent);
    fireEvent.click(within(list).getByRole("switch", { name: "Single-key shortcuts" }));
    expect(localStorage.getItem("pt.singleKeys")).toBe("false");
    fireEvent.click(within(list).getByTestId("pt-key-list-close"));
    await waitFor(() => expect(screen.queryByTestId("pt-key-list")).toBeNull());
    key("q");
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("false");
  });

  it("Ctrl+K opens a WAI-ARIA combobox of coins and views; Enter on a view goes there", async () => {
    render(<Shell />);
    await act(async () => {});
    key("k", { ctrlKey: true });
    const input = await screen.findByRole("combobox", { name: "Coin or view" });
    const list = screen.getByRole("listbox");
    expect(input.getAttribute("aria-controls")).toBe(list.id);
    expect(within(list).getAllByRole("option").map((o) => o.textContent)).toEqual(
      expect.arrayContaining([expect.stringContaining("Screen"), expect.stringContaining("SHIB")]));
    fireEvent.change(input, { target: { value: "time" } });
    const options = within(list).getAllByRole("option");
    expect(options).toHaveLength(1);
    expect(input.getAttribute("aria-activedescendant")).toBe(options[0].id);
    expect(options[0].getAttribute("aria-selected")).toBe("true");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(nav.push).toHaveBeenCalledWith("/pair-trading/timeline");
    // While the palette was open its input had focus: typing q there typed, it did not switch the mode.
    expect(html.getAttribute(QUANT_MODE_ATTR)).toBe("false");
  });

  it("picking a coin in the palette on the Screen page leaves focus on that coin's row", async () => {
    const scrollIntoView = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = vi.fn(); // not in jsdom
    window.history.replaceState(null, "", "/pair-trading");
    try {
      render(<Shell><button type="button" data-testid="pt-detail-SHIB">SHIB</button></Shell>);
      await act(async () => {});
      const opener = screen.getByRole("textbox", { name: "search" });
      opener.focus();
      key("k", { ctrlKey: true }, opener);
      const input = await screen.findByRole("combobox", { name: "Coin or view" });
      // The dialog's focus trap is active (focus inside it) before the pick, as for a person typing.
      await waitFor(() => expect(screen.getByTestId("pt-palette").contains(document.activeElement)).toBe(true));
      fireEvent.change(input, { target: { value: "SHIB" } });
      fireEvent.keyDown(input, { key: "Enter" });
      await waitFor(() => expect(screen.queryByTestId("pt-palette")).toBeNull());
      await waitFor(() => expect(document.activeElement).toBe(screen.getByTestId("pt-detail-SHIB")));
      expect(nav.push).not.toHaveBeenCalled();
    } finally {
      Element.prototype.scrollIntoView = scrollIntoView;
      window.history.replaceState(null, "", "/");
    }
  });

  it("x and ⇄ swap the legs through selection.ts", async () => {
    nav.query = "long=SHIB&short=MNT";
    render(<Shell />);
    await screen.findByTestId("pt-swap-legs");
    fireEvent.click(screen.getByTestId("pt-swap-legs"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=MNT&short=SHIB", { scroll: false });
    key("x");
    expect(nav.replace).toHaveBeenCalledTimes(2);
  });

  it("swap and Clear keep the Timeline and view keys in the URL (D-10)", async () => {
    nav.path = "/pair-trading/timeline";
    nav.query = "long=SHIB&short=MNT&tl_from=2026-11-01&tl_to=2026-12-01&tl_lanes=l1,l2&tl_asof=2026-12-11T16:00:00Z&pt_tab=pairs";
    render(<Shell />);
    fireEvent.click(await screen.findByTestId("pt-swap-legs"));
    expect(nav.replace).toHaveBeenLastCalledWith(
      "/pair-trading/timeline?long=MNT&short=SHIB&tl_from=2026-11-01&tl_to=2026-12-01&tl_lanes=l1,l2&tl_asof=2026-12-11T16:00:00Z&pt_tab=pairs",
      { scroll: false });
    fireEvent.click(within(screen.getByTestId("pt-long-leg")).getByRole("button", { name: "Clear" }));
    expect(nav.replace).toHaveBeenLastCalledWith(
      "/pair-trading/timeline?short=MNT&tl_from=2026-11-01&tl_to=2026-12-01&tl_lanes=l1,l2&tl_asof=2026-12-11T16:00:00Z&pt_tab=pairs",
      { scroll: false });
  });
});

describe("selection bar edges (UI-2)", () => {
  it("each chosen leg carries its tint and edge; an empty leg its dashed rule", async () => {
    nav.query = "long=SHIB";
    render(<Shell />);
    const long = await screen.findByTestId("pt-long-leg");
    expect(long.className).toContain("pt-leg--long");
    expect(long.className).toContain("pt-edge--long");
    expect(long.querySelector(".pt-leg-mark--long")).toBeTruthy();
    expect(screen.getByTestId("pt-short-leg").querySelector(".pt-leg-mark--none")).toBeTruthy();
    expect(screen.getByTestId("pt-selection-bar").getAttribute("data-board-surface")).toBe("comparison");
  });
});

describe("section status load order (UI spec 5.3)", () => {
  it("/section starts only after the coin list settles, and /collection only when its disclosure opens", async () => {
    const { promise: universe, resolve: settle } = Promise.withResolvers<UniverseResponse>();
    const section = vi.fn(() => Promise.resolve(sectionResponse()));
    const collection = vi.fn(() => new Promise<never>(() => {}));
    render(
      <UniverseProvider fetchData={() => universe}>
        <SectionStatus fetchData={section} fetchCollection={collection} />
      </UniverseProvider>,
    );
    expect(screen.getByTestId("pt-section-status-loading")).toBeTruthy();
    expect(section).not.toHaveBeenCalled();
    await act(async () => settle(universeResponse()));
    await screen.findByTestId("pt-section-status");
    expect(section).toHaveBeenCalledTimes(1);
    expect(collection).not.toHaveBeenCalled();
    expect(screen.getByTestId("pt-status-summary").textContent).toContain("coins · list date");
  });
});
