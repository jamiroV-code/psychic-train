// Time as the section prints it (UI spec 5.4). Every printed time is UTC with the suffix, as the timetable prints it.
// The readout may add the device's local time for the bar under the pointer, with its zone's city name: formatting
// only, never a URL key and never sent to the API.

const pad = (n: number) => String(n).padStart(2, "0");

/** 1_765_468_800_000 -> "2025-12-11 16:00 UTC"; `seconds` adds ":SS". A non-finite value reads "no time". */
export function formatUtc(ms: number, { seconds = false }: { seconds?: boolean } = {}): string {
  if (!Number.isFinite(ms)) return "no time";
  const d = new Date(ms);
  const date = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}`;
  const time = `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}${seconds ? `:${pad(d.getUTCSeconds())}` : ""}`;
  return `${date} ${time} UTC`;
}

/** The city of an IANA zone: "Europe/Brussels" -> "Brussels", "America/Argentina/Buenos_Aires" -> "Buenos Aires". */
export function zoneCity(zone: string): string {
  const last = zone.split("/").at(-1) ?? zone;
  return last.replaceAll("_", " ");
}

/** The device's zone (from `Intl`), or null when it cannot be read. */
export function deviceZone(): string | null {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch {
    return null;
  }
}

/** "17:00 Brussels": the device's local time of `ms` with its zone's city, or null when the device runs on UTC (the
 *  UTC time already says it) or its zone is unknown. */
export function localTimeNote(ms: number, zone: string | null = deviceZone()): string | null {
  if (!Number.isFinite(ms) || !zone || zone === "UTC" || zone === "Etc/UTC") return null;
  const hm = new Intl.DateTimeFormat("en-GB", { timeZone: zone, hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
    .format(new Date(ms));
  return `${hm} ${zoneCity(zone)}`;
}

/** "16:00 UTC · 17:00 Brussels" for a readout; the UTC part alone when there is no local note. */
export function readoutTime(ms: number, zone: string | null = deviceZone()): string {
  const utc = formatUtc(ms).slice(11);
  const local = localTimeNote(ms, zone);
  return local ? `${utc} · ${local}` : utc;
}
