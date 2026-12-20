import { expect, type Page } from "@playwright/test";

/** The market context bar shows every figure whole: none reaches past the bar's edge or sits under the Conditions
 *  button (owner 19-12-26: the line was cut off by the button). Whole figures may wrap to a second line. */
export async function expectContextBarFits(page: Page): Promise<void> {
  const r = await page.getByTestId("pt-context-bar").evaluate((bar) => {
    const box = (el: Element) => el.getBoundingClientRect();
    const b = box(bar);
    const btn = box(bar.querySelector('[data-testid="pt-context-open"]')!);
    return [...bar.querySelectorAll(".pt-context-bar__fig")].map((f) => {
      const x = box(f);
      const underButton = x.left < btn.right && btn.left < x.right && x.top < btn.bottom && btn.top < x.bottom;
      return { text: f.textContent ?? "", inside: x.left >= b.left - 0.5 && x.right <= b.right + 0.5,
               underButton, clipped: (f as HTMLElement).scrollWidth > Math.ceil(x.width) + 1 };
    });
  });
  expect(r.length).toBe(5);
  expect(r.filter((f) => !f.inside || f.underButton || f.clipped)).toEqual([]);
}
