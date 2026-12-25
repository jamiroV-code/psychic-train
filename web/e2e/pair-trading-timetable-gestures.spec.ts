/**
 * Timetable v2 Slice 1b, TT-68 (frozen 10.5): in a real CSS engine the gesture units are registered (`--x` and `--tx`
 * as <length>, `--k` as <number>), and during a preview frame every mounted mark's computed transform is a matrix,
 * never `none` (a unitless `--x` would make it `none` and stack every mark at x = 0). jsdom does not compute `calc`.
 * Same seeded stack as `pair-trading-timeline.spec.ts`.
 */
import { expect, humanClick, test } from "./test-base";
import fs from "node:fs";
import path from "node:path";

function facts(): { long: string; short: string } {
  return JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).timeline;
}

test.use({
  allowExpectedErrors: {
    http: [{ url: /\/api\/catalog\/series\b/, status: 404 }],
    reason: "/pair-trading/timeline probes optional Step-2 /api/catalog/series endpoint (404 until Step 2)",
  },
});

test.describe("/pair-trading/timeline gesture units (TT-68)", () => {
  test("the three units are registered and every mounted mark is a matrix during a zoom preview", async ({ page }) => {
    const f = facts();
    await page.goto(`/pair-trading/timeline?long=${f.long}&short=${f.short}`);
    await humanClick(page, page.getByRole("button", { name: "All", exact: true }));
    await expect(page.locator(".pt-tl-marks [data-mark]").first()).toBeVisible();
    const r = await page.evaluate(async () => {
      const declared = (name: string, value: string) => {
        const el = document.createElement("div");
        el.style.setProperty(name, value);
        document.body.appendChild(el);
        const v = getComputedStyle(el).getPropertyValue(name).trim();
        el.remove();
        return v;
      };
      const registered = { x: declared("--x", "5"), tx: declared("--tx", "5"), k: declared("--k", "wide") };
      const plot = document.querySelector<HTMLElement>('[data-testid="pt-tl-plot"]')!;
      const box = plot.getBoundingClientRect();
      plot.dispatchEvent(new WheelEvent("wheel", { ctrlKey: true, deltaY: -120, clientX: box.left + box.width / 2,
                                                   clientY: box.top + 60, bubbles: true, cancelable: true }));
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
      const marks = [...document.querySelectorAll<HTMLElement>(".pt-tl-marks [data-mark]")];
      return {
        registered,
        preview: document.querySelector('[data-testid="pt-tl-lanes"]')!.classList.contains("is-preview"),
        k: getComputedStyle(document.querySelector(".pt-tl-marks")!).getPropertyValue("--k").trim(),
        transforms: marks.map((m) => getComputedStyle(m).transform),
      };
    });
    expect(r.registered).toEqual({ x: "0px", tx: "0px", k: "1" });
    expect(r.preview).toBe(true);
    expect(Number(r.k)).toBeGreaterThan(1);
    expect(r.transforms.length).toBeGreaterThan(0);
    expect(r.transforms.filter((t) => !t.startsWith("matrix"))).toEqual([]);
    await expect(page.getByTestId("pt-tl-lanes")).not.toHaveClass(/is-preview/);
  });
});
