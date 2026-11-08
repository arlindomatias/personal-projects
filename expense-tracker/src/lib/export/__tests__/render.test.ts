import { describe, expect, it } from "vitest";
import { csvCell, fileName, render, sha256, toCSV, toHTML, toJSON, toMarkdown, toTSV } from "../render";
import { buildReport } from "../templates";
import { NOW, SAMPLE } from "./fixtures";

const ledger = buildReport(SAMPLE, "ledger", { period: "all" }, NOW);

describe("CSV", () => {
  it("full ledger is a plain re-importable table in the original column order", () => {
    const lines = toCSV(ledger).replace(/^﻿/, "").split("\r\n");
    expect(lines[0]).toBe("Date,Category,Amount,Description");
    expect(lines).toHaveLength(SAMPLE.length + 1);
    expect(lines).toContain('2026-11-02,Food,12.50,"Lunch, with ""friends"""');
  });
  it("guards against formula injection without mangling signed numbers", () => {
    expect(csvCell("=HYPERLINK(evil)")).toBe("'=HYPERLINK(evil)");
    expect(csvCell("@SUM(A1)")).toBe("'@SUM(A1)");
    expect(csvCell("-")).toBe("-");
    expect(csvCell("+867%")).toBe("+867%");
    expect(csvCell("-12.50")).toBe("-12.50");
    expect(csvCell("-1+cmd")).toBe("'-1+cmd");
  });
  it("report templates include a title block and totals", () => {
    const csv = toCSV(buildReport(SAMPLE, "monthly", { period: "this-year", categories: ["Food"] }, NOW));
    expect(csv).toContain("Monthly Summary\r\n2026\r\nCategories: Food");
    expect(csv).toMatch(/Total,2,\$52\.50/);
  });
  it("TSV never contains stray tabs or newlines inside cells", () => {
    for (const line of toTSV(ledger).split("\r\n")) expect(line.split("\t").length).toBeLessThanOrEqual(4);
  });
});

describe("other formats", () => {
  it("HTML escapes user content", () => {
    const html = toHTML(ledger);
    expect(html).not.toContain("<script>x");
    expect(html).toContain("&#60;script&#62;");
  });
  it("Markdown escapes pipes and neutralises link syntax", () => {
    const md = toMarkdown(ledger);
    expect(md).toContain("Groceries \\| weekly");
    expect(md).not.toMatch(/\[link\]\(javascript/);
  });
  it("JSON is structured with metadata", () => {
    const j = JSON.parse(toJSON(ledger));
    expect(j.recordCount).toBe(SAMPLE.length);
    expect(j.tables[0].rows[0]).toHaveProperty("Amount");
  });
  it("filenames derive from the report or a sanitised custom name", () => {
    expect(fileName(buildReport(SAMPLE, "tax", { period: "last-year" }, NOW), "pdf")).toBe("spendwise-tax-report-2025.pdf");
    expect(fileName(ledger, "csv", "My: export?")).toBe("My-export.csv");
    expect(fileName(ledger, "csv", "???")).toBe("spendwise-expense-ledger-all-time.csv");
  });
  it("every format renders a non-empty blob", () => {
    for (const f of ["csv", "pdf", "json", "markdown", "html"] as const) expect(render(ledger, f).size).toBeGreaterThan(100);
  });
});

describe("sha256", () => {
  it("hashes when Web Crypto is available", async () => {
    expect(await sha256(new Blob(["abc"]))).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  });
  it("returns undefined instead of throwing when Web Crypto is missing (plain-HTTP origins)", async () => {
    const original = globalThis.crypto;
    Object.defineProperty(globalThis, "crypto", { value: {}, configurable: true });
    try {
      expect(await sha256(new Blob(["abc"]))).toBeUndefined();
    } finally {
      Object.defineProperty(globalThis, "crypto", { value: original, configurable: true });
    }
  });
});
