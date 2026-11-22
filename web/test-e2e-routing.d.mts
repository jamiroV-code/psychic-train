export type E2ESuite = "standard" | "d18";

export interface E2ERun {
  suite: E2ESuite;
  args: string[];
}

export function planE2ERuns(args: string[], d18AlreadySelected?: boolean): E2ERun[];
