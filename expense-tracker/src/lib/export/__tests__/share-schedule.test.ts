import { describe, expect, it } from "vitest";
import { describeCadence, isDue, nextRun } from "../schedule";
import { decodeShare, encodeShare } from "../share";
import { buildReport } from "../templates";
import type { Schedule } from "../types";
import { NOW, SAMPLE } from "./fixtures";

const b64 = (s: string) => Buffer.from(s).toString("base64url");

describe("share links", () => {
  it("round-trips a report through the compressed fragment", async () => {
    const report = buildReport(SAMPLE, "tax", { period: "all", redact: true }, NOW);
    const frag = await encodeShare({ v: 1, report, createdAt: NOW.toISOString(), expiresAt: null });
    expect(frag[0]).toBe("z");
    expect((await decodeShare(frag)).report).toEqual(report);
  });
  it("redacted links do not contain the hidden descriptions at all", async () => {
    const report = buildReport(SAMPLE, "ledger", { period: "all", redact: true }, NOW);
    const frag = await encodeShare({ v: 1, report, createdAt: NOW.toISOString(), expiresAt: null });
    const decoded = JSON.stringify(await decodeShare(frag));
    expect(decoded).not.toContain("Groceries");
  });
  it("rejects truncated, garbage and wrongly-shaped payloads", async () => {
    const frag = await encodeShare({ v: 1, report: buildReport(SAMPLE, "monthly", { period: "all" }, NOW), createdAt: NOW.toISOString(), expiresAt: null });
    await expect(decodeShare(frag.slice(0, -12))).rejects.toThrow();
    await expect(decodeShare("xnotalink")).rejects.toThrow();
    await expect(decodeShare("j" + b64(JSON.stringify({ v: 1, report: { tables: "nope" } })))).rejects.toThrow();
    const bad = { v: 1, createdAt: NOW.toISOString(), expiresAt: null, report: { template: "ledger", title: "t", subtitle: "s", recordCount: 1, highlights: [], tables: [{ heading: "h", columns: ["a"], rows: [[{ evil: 1 }]] }] } };
    await expect(decodeShare("j" + b64(JSON.stringify(bad)))).rejects.toThrow();
  });
});

describe("schedules", () => {
  const base = { frequency: "daily", time: "09:00", weekday: 1, monthday: 1 } as const;
  it("computes the next daily, weekly and monthly run", () => {
    expect(nextRun(base, new Date(2026, 10, 9, 10)).toString()).toBe(new Date(2026, 10, 10, 9).toString());
    expect(nextRun({ ...base, frequency: "weekly", weekday: 5 }, new Date(2026, 10, 9, 10)).getDate()).toBe(13);
    expect(nextRun({ ...base, frequency: "monthly", monthday: 31 }, new Date(2026, 1, 1)).getDate()).toBe(28);
    expect(nextRun({ ...base, frequency: "monthly", monthday: 1 }, new Date(2026, 11, 1, 9)).getMonth()).toBe(0);
  });
  it("catches up missed runs, respects pause", () => {
    const s = { ...base, id: "s", name: "n", template: "ledger", period: "all", format: "csv", destination: "download", active: true, createdAt: new Date(2026, 10, 1).toISOString(), lastRunAt: new Date(2026, 10, 5, 9).toISOString() } satisfies Schedule;
    expect(isDue(s, new Date(2026, 10, 8, 12))).toBe(true);
    expect(isDue(s, new Date(2026, 10, 6, 8, 59))).toBe(false);
    expect(isDue({ ...s, active: false }, new Date(2026, 10, 8, 12))).toBe(false);
  });
  it("describes cadences in plain English", () => {
    expect(describeCadence({ ...base, frequency: "monthly", monthday: 2, time: "14:05" })).toBe("Monthly on the 2nd at 2:05 PM");
    expect(describeCadence({ ...base, frequency: "monthly", monthday: 31 })).toBe("Monthly on the last day at 9:00 AM");
  });
});
