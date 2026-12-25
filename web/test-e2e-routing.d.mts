export type E2ESuite = "standard" | "d18" | "b2";

export interface E2ERun {
  suite: E2ESuite;
  args: string[];
}

export function buildB2Env(
  baseEnv: Record<string, string | undefined>,
  cacheRoot: string,
): Record<string, string | undefined>;

export function planE2ERuns(
  args: string[],
  d18AlreadySelected?: boolean,
  b2AlreadySelected?: boolean,
): E2ERun[];
