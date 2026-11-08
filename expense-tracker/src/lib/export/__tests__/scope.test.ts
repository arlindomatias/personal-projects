import { describe, expect, it } from "vitest";
import { applyScope, describeCategories, periodRange, sanitizeFilename, scopeError } from "../scope";
import { NOW, SAMPLE } from "./fixtures";

describe("periodRange", () => {
  it("resolves relative periods against now", () => {
    expect(periodRange({ period: "this-month" }, NOW)).toMatchObject({ from: "2026-11-01", to: "2026-11-30" });
    expect(periodRange({ period: "last-month" }, NOW)).toMatchObject({ from: "2026-10-01", to: "2026-10-31" });
    expect(periodRange({ period: "last-90-days" }, NOW)).toMatchObject({ from: "2026-08-11", to: "2026-11-08" });
    expect(periodRange({ period: "last-year" }, NOW)).toMatchObject({ from: "2025-01-01", to: "2025-12-31", label: "2025" });
    expect(periodRange({ period: "all" }, NOW)).toMatchObject({ from: "", to: "" });
  });
  it("handles January rolling back to December for last-month", () => {
    expect(periodRange({ period: "last-month" }, new Date(2026, 0, 15))).toMatchObject({ from: "2025-12-01", to: "2025-12-31" });
  });
  it("supports open-ended custom ranges", () => {
    expect(periodRange({ period: "custom", from: "2026-01-01", to: "" }, NOW).label).toMatch(/^From /);
    expect(periodRange({ period: "custom" }, NOW).label).toBe("All time");
  });
});

describe("applyScope", () => {
  it("filters by period and categories together", () => {
    const rows = applyScope(SAMPLE, { period: "this-year", categories: ["Food", "Bills"] }, NOW);
    expect(rows.map((e) => e.category).sort()).toEqual(["Bills", "Food", "Food"]);
  });
  it("treats empty or complete category lists as 'all'", () => {
    expect(applyScope(SAMPLE, { period: "all", categories: [] }, NOW)).toHaveLength(SAMPLE.length);
    expect(describeCategories({ period: "all", categories: ["Food", "Transportation", "Entertainment", "Shopping", "Bills", "Other"] })).toBe("");
  });
  it("custom range is inclusive", () => {
    expect(applyScope(SAMPLE, { period: "custom", from: "2026-10-01", to: "2026-10-15" }, NOW)).toHaveLength(2);
  });
});

describe("validation and filenames", () => {
  it("rejects inverted custom ranges", () => {
    expect(scopeError({ period: "custom", from: "2026-05-01", to: "2026-04-01" })).toMatch(/Start date/);
    expect(scopeError({ period: "custom", from: "2026-04-01", to: "2026-04-01" })).toBeNull();
  });
  it("sanitises filenames for every OS", () => {
    expect(sanitizeFilename('  Q3 report: "final"/v2?  ')).toBe("Q3-report-final-v2");
    expect(sanitizeFilename("...")).toBe("");
    expect(sanitizeFilename("Café résumé")).toBe("Cafe-resume");
  });
});
