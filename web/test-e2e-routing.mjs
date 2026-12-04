const EXECUTION_OPTIONS_WITH_VALUES = new Set([
  "-c",
  "-j",
  "--browser",
  "--config",
  "--global-timeout",
  "--max-failures",
  "--output",
  "--project",
  "--repeat-each",
  "--reporter",
  "--retries",
  "--shard",
  "--test-dir",
  "--timeout",
  "--trace",
  "--tsconfig",
  "--ui-host",
  "--ui-port",
  "--workers",
]);

const TEST_SELECTOR_OPTIONS = new Set([
  "--grep",
  "-g",
  "--grep-invert",
  "--only-changed",
  "--last-failed",
  "--test-list",
]);

function requestsDailyGap(args) {
  return args.some((arg) => /(?:^|[\\/])daily-data-gap\.spec\.ts(?::\d+(?::\d+)?)?$/i.test(arg)) ||
    args.some((arg, index) => (arg === "--grep" || arg === "-g") && /daily[-\s]?data[-\s]?gap|stored daily gaps/i.test(args[index + 1] ?? "")) ||
    args.some((arg) => /^--grep=.*(?:daily[-\s]?data[-\s]?gap|stored daily gaps)/i.test(arg));
}

function hasTestSelector(args) {
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    const option = arg.split("=", 1)[0];
    if (TEST_SELECTOR_OPTIONS.has(option)) return true;
    if (arg.startsWith("-")) {
      if (!arg.includes("=") && EXECUTION_OPTIONS_WITH_VALUES.has(arg)) index += 1;
      continue;
    }
    return true;
  }
  return false;
}

export function planE2ERuns(args, d18AlreadySelected = false) {
  if (d18AlreadySelected || requestsDailyGap(args)) {
    return [{ suite: "d18", args }];
  }
  if (hasTestSelector(args)) {
    return [{ suite: "standard", args }];
  }
  return [
    { suite: "standard", args },
    { suite: "d18", args: ["e2e/daily-data-gap.spec.ts", ...args] },
  ];
}
