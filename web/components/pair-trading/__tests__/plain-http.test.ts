import { afterEach, describe, expect, it, vi } from "vitest";

import { SCAN_STUDY_DEFAULT, STUDY_DEFAULT } from "@/lib/api/pair-trading/timeline";
import { copyText } from "@/lib/pair-trading/clipboard";
import { definitionHash, sha256Hex } from "@/lib/pair-trading/journal";
import { sha256HexSync } from "@/lib/pair-trading/sha256";

const enc = (s: string) => new TextEncoder().encode(s);

describe("the site works on plain http (no crypto.subtle, no navigator.clipboard)", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("the plain-JS SHA-256 matches the standard vectors and crypto.subtle", async () => {
    expect(sha256HexSync(enc(""))).toBe("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    expect(sha256HexSync(enc("abc"))).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    for (const s of ["a".repeat(55), "a".repeat(56), "a".repeat(64), "é ✓ 日本 " .repeat(40)]) {
      const buf = await crypto.subtle.digest("SHA-256", enc(s));
      const want = [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
      expect(sha256HexSync(enc(s))).toBe(want);
    }
  });

  it("the journal's hash still works without crypto.subtle", async () => {
    const withSubtle = await definitionHash({ preset: "7d_14d" });
    vi.stubGlobal("crypto", {});
    expect(await definitionHash({ preset: "7d_14d" })).toBe(withSubtle);
    expect(await sha256Hex("abc")).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  });

  it("copying falls back to the textarea route and reports whether it copied", async () => {
    vi.stubGlobal("navigator", {});
    const exec = vi.fn(() => true);
    Object.defineProperty(document, "execCommand", { value: exec, configurable: true });
    expect(await copyText("http://x/y")).toBe(true);
    expect(exec).toHaveBeenCalledWith("copy");
    exec.mockReturnValue(false);
    expect(await copyText("http://x/y")).toBe(false);
  });

  it("the scan's event-aligned panels line events up by when they became known", () => {
    expect(SCAN_STUDY_DEFAULT.align_by).toBe("known_at");
    expect({ ...SCAN_STUDY_DEFAULT, align_by: STUDY_DEFAULT.align_by }).toEqual(STUDY_DEFAULT);
  });
});
