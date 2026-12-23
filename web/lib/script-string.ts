const UNSAFE: Record<string, string> = { "<": "\\u003C", ">": "\\u003E", "\u2028": "\\u2028", "\u2029": "\\u2029" };

/** `value` as a string literal for code inside an inline <script>. JSON.stringify already escapes quotes and
 *  backslashes; this adds the characters that could close the script tag. */
export function scriptString(value: string): string {
  return JSON.stringify(value).replace(/[<>\u2028\u2029]/g, (char) => UNSAFE[char]);
}
