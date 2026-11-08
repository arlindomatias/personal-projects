import { describe, expect, it } from "vitest";
import { PERIODS } from "../scope";
import { TEMPLATES, buildReport, ledgerFromRows } from "../templates";
import { NOW, SAMPLE, exp } from "./fixtures";

describe("templates", () => {
  it("every template x period produces well-formed tables", () => {
    for (const t of TEMPLATES)
      for (const p of PERIODS) {
        const r = buildReport(SAMPLE, t.id, { period: p.id }, NOW);
        for (const table of r.tables) {
          for (const row of table.rows) expect(row).toHaveLength(table.columns.length);
          if (table.footer) expect(table.footer).toHaveLength(table.columns.length);
        }
      }
  });

  it("monthly summary computes month-over-month change and handles the first month", () => {
    const r = buildReport(SAMPLE, "monthly", { period: "this-year" }, NOW);
    const rows = r.tables[0].rows;
    expect(rows.map((x) => x[0])).toEqual(["March 2026", "September 2026", "October 2026", "November 2026"]);
    expect(rows[0][3]).toBe("-");
    expect(rows[2]).toEqual(["October 2026", "2", "$290.00", "+867%", "Shopping"]);
  });

  it("tax report has category subtotals that add up", () => {
    const r = buildReport(SAMPLE, "tax", { period: "last-year" }, NOW);
    expect(r.subtitle).toBe("Tax period: 2025");
    expect(r.tables[0].rows).toEqual([
      ["Bills", "1", "$120.00", "61.5%"],
      ["Other", "1", "$75.00", "38.5%"],
    ]);
    expect(r.tables[0].footer?.[2]).toBe("$195.00");
  });

  it("ledger honours sort, redaction and category scope", () => {
    const r = buildReport(SAMPLE, "ledger", { period: "all", sort: "amount-desc", redact: true, categories: ["Bills", "Food"] }, NOW);
    expect(r.tables[0].rows.map((x) => x[2])).toEqual(["120.00", "99.00", "40.00", "12.50"]);
    expect(r.tables[0].rows.every((x) => x[3] === "[hidden]")).toBe(true);
    expect(r.scopeNote).toBe("Food, Bills");
  });

  it("redaction is ignored for templates without descriptions", () => {
    expect(buildReport(SAMPLE, "category", { period: "all", redact: true }, NOW).redacted).toBeFalsy();
  });

  it("empty periods produce empty, valid reports", () => {
    const r = buildReport([exp("2020-01-01", "Food", 1)], "monthly", { period: "this-month" }, NOW);
    expect(r.recordCount).toBe(0);
    expect(r.tables[0].rows).toEqual([]);
  });

  it("ledgerFromRows keeps the caller's order when asked", () => {
    const r = ledgerFromRows(SAMPLE.slice(0, 3), "Filtered", "amount-asc");
    expect(r.tables[0].rows.map((x) => x[2])).toEqual(["12.50", "99.00", "250.00"]);
  });

  it("scales linearly (10k rows well under a second)", () => {
    const many = Array.from({ length: 10_000 }, (_, i) => exp(`2026-${String((i % 12) + 1).padStart(2, "0")}-01`, "Food", i % 100));
    const t = performance.now();
    for (const tpl of TEMPLATES) buildReport(many, tpl.id, { period: "all" }, NOW);
    expect(performance.now() - t).toBeLessThan(1000);
  });
});
