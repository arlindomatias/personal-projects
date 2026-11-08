import type { Frequency, Schedule } from "./types";

export const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

const daysInMonth = (d: Date) => new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();

/** Next local time strictly after `after` at which the schedule should fire. */
export function nextRun(s: Pick<Schedule, "frequency" | "time" | "weekday" | "monthday">, after: Date): Date {
  const [hh, mm] = s.time.split(":").map(Number);
  for (let i = 0; i <= 400; i++) {
    const d = new Date(after.getFullYear(), after.getMonth(), after.getDate() + i, hh, mm, 0, 0);
    if (d <= after) continue;
    if (s.frequency === "daily") return d;
    if (s.frequency === "weekly" && d.getDay() === s.weekday) return d;
    if (s.frequency === "monthly" && d.getDate() === Math.min(s.monthday, daysInMonth(d))) return d;
  }
  throw new Error("Could not compute next run");
}

/** A schedule is due if its next run after the last run (or creation) is in the past. */
export function isDue(s: Schedule, now: Date): boolean {
  return s.active && nextRun(s, new Date(s.lastRunAt ?? s.createdAt)) <= now;
}

const ordinal = (n: number) => {
  const v = n % 100;
  return n + (["th", "st", "nd", "rd"][(v - 20) % 10] ?? ["th", "st", "nd", "rd"][v] ?? "th");
};

export function describeCadence(s: Pick<Schedule, "frequency" | "time" | "weekday" | "monthday">): string {
  const [hh, mm] = s.time.split(":").map(Number);
  const time = new Date(2000, 0, 1, hh, mm).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  const map: Record<Frequency, string> = {
    daily: `Every day at ${time}`,
    weekly: `Every ${WEEKDAYS[s.weekday]} at ${time}`,
    monthly: `Monthly on the ${s.monthday >= 31 ? "last day" : ordinal(s.monthday)} at ${time}`,
  };
  return map[s.frequency];
}

export function relativeTime(iso: string | Date, now = new Date()): string {
  const t = typeof iso === "string" ? new Date(iso) : iso;
  const diff = (t.getTime() - now.getTime()) / 1000;
  const abs = Math.abs(diff);
  const rtf = new Intl.RelativeTimeFormat("en-US", { numeric: "auto" });
  if (abs < 45) return diff < 0 ? "just now" : "in a moment";
  if (abs < 3600) return rtf.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(Math.round(diff / 86400), "day");
  return t.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}
