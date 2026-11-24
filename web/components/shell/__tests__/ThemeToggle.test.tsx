import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeToggle } from "@/components/shell/ThemeToggle";
import { PALETTE_BOOT_SCRIPT, PALETTE_STORAGE_KEY } from "@/lib/palette";

function boot() {
  new Function(PALETTE_BOOT_SCRIPT)();
}

beforeEach(() => {
  localStorage.clear();
  document.documentElement.dataset.theme = "terminus";
  document.documentElement.dataset.palette = "paper";
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  localStorage.clear();
  delete document.documentElement.dataset.palette;
  delete document.documentElement.dataset.theme;
});

describe("Paper and Dusk preference", () => {
  it("applies the stored choice before mounting, then preserves a new choice across remount and boot", () => {
    localStorage.setItem(PALETTE_STORAGE_KEY, "dusk");
    boot();
    expect(document.documentElement.dataset.palette).toBe("dusk");
    const first = render(<ThemeToggle />);
    expect(screen.getByRole("button", { name: "Dusk" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "Paper" }));
    expect(document.documentElement.dataset.palette).toBe("paper");
    expect(document.documentElement.dataset.theme).toBe("terminus");
    expect(localStorage.getItem(PALETTE_STORAGE_KEY)).toBe("paper");
    first.unmount();
    document.documentElement.dataset.palette = "dusk";
    boot();
    render(<ThemeToggle />);
    expect(screen.getByRole("button", { name: "Paper" })).toHaveAttribute("aria-pressed", "true");
  });

  it.each([null, "invalid"])("defaults to Paper for stored value %s", (saved) => {
    if (saved !== null) localStorage.setItem(PALETTE_STORAGE_KEY, saved);
    document.documentElement.dataset.palette = "dusk";
    boot();
    expect(document.documentElement.dataset.palette).toBe("paper");
  });

  it("still changes the current palette when storage access is denied", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new DOMException("Denied", "SecurityError"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new DOMException("Denied", "SecurityError"); });
    render(<ThemeToggle />);
    fireEvent.click(screen.getByRole("button", { name: "Dusk" }));
    expect(document.documentElement.dataset.palette).toBe("dusk");
    expect(screen.getByRole("button", { name: "Dusk" })).toHaveAttribute("aria-pressed", "true");
  });
});
