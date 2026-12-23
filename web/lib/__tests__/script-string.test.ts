import { describe, expect, it } from "vitest";

import { scriptString } from "@/lib/script-string";

describe("scriptString", () => {
  it.each(["pt.quantMode", 'a"b', "a\\b", '"+alert(1)+"', "</script><script>", "a\u2028b\u2029c"])(
    "reads back unchanged: %j",
    (value) => {
      const code = scriptString(value);
      expect(new Function(`return ${code}`)()).toBe(value);
      expect(code).not.toMatch(/[<>\u2028\u2029]/);
    },
  );
});
