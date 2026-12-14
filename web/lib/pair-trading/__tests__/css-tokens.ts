// CSS custom-property parsing for the Pair Trading token tests. Tolerant of formatting: comments, any whitespace or
// line endings around selectors, braces and declarations, and several blocks with the same selector.
const stripComments = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");

function declarations(body: string): Record<string, string> {
  return Object.fromEntries([...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
}

/** Custom properties of every block whose selector matches `selector` exactly, later blocks over earlier ones. */
export function blocks(css: string, selector: RegExp): Record<string, string> {
  const re = new RegExp(`(?:^|[};])\\s*${selector.source}\\s*\\{([^}]*)\\}`, "g");
  return Object.assign({}, ...[...stripComments(css).matchAll(re)].map((m) => declarations(m[1])));
}

/** Tokens as the browser resolves them per palette: `:root`, then `:root[data-palette="dusk"]` over it. */
export function paletteTokens(css: string): { paper: Record<string, string>; dusk: Record<string, string> } {
  const paper = blocks(css, /:root/);
  const dusk = { ...paper, ...blocks(css, /:root\s*\[\s*data-palette\s*=\s*["']?dusk["']?\s*\]/) };
  if (Object.keys(paper).length === 0) throw new Error("no :root token block found");
  return { paper, dusk };
}

/** Every custom property declared anywhere in the stylesheet. */
export function definedTokens(css: string): string[] {
  return [...new Set([...stripComments(css).matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]))];
}

/** Every custom property read through `var(…)`, fallbacks included, sorted. */
export function usedTokens(css: string): string[] {
  return [...new Set([...stripComments(css).matchAll(/var\(\s*(--[\w-]+)/g)].map((m) => m[1]))].sort();
}
