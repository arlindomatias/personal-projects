import { describe, expect, it } from "vitest";
import { reportToPdf, toPdfText } from "../pdf";
import { buildReport } from "../templates";
import { NOW, SAMPLE, exp } from "./fixtures";

const latin1 = (b: Uint8Array) => Array.from(b, (c) => String.fromCharCode(c)).join("");

/** Checks the structural invariants a PDF reader relies on. */
function assertWellFormed(pdf: string) {
  expect(pdf.startsWith("%PDF-1.4")).toBe(true);
  expect(pdf.trimEnd().endsWith("%%EOF")).toBe(true);
  const startxref = Number(pdf.match(/startxref\n(\d+)/)![1]);
  expect(pdf.slice(startxref, startxref + 4)).toBe("xref");
  const entries = [...pdf.slice(startxref).matchAll(/^(\d{10}) 00000 n $/gm)].map((m) => Number(m[1]));
  entries.forEach((offset, i) => expect(pdf.slice(offset).startsWith(`${i + 1} 0 obj`)).toBe(true));
  for (const m of pdf.matchAll(/<< \/Length (\d+) >>\nstream\n/g)) {
    const start = m.index! + m[0].length;
    expect(pdf.slice(start + Number(m[1]), start + Number(m[1]) + 10)).toBe("\nendstream");
  }
}

describe("PDF writer", () => {
  it("produces a structurally valid document for every template", () => {
    for (const t of ["ledger", "tax", "monthly", "category"] as const) assertWellFormed(latin1(reportToPdf(buildReport(SAMPLE, t, { period: "all" }, NOW))));
  });
  it("paginates large reports and numbers the pages", () => {
    const many = Array.from({ length: 300 }, (_, i) => exp("2026-05-01", "Food", i, `Item ${i}`));
    const pdf = latin1(reportToPdf(buildReport(many, "ledger", { period: "all" }, NOW)));
    assertWellFormed(pdf);
    const pages = Number(pdf.match(/\/Type \/Pages \/Count (\d+)/)![1]);
    expect(pages).toBeGreaterThan(5);
    expect(pdf).toContain(`(Page ${pages} of ${pages})`);
  });
  it("handles empty reports", () => {
    const pdf = latin1(reportToPdf(buildReport([], "ledger", { period: "all" }, NOW)));
    assertWellFormed(pdf);
    expect(pdf).toContain("No records match");
  });
  it("escapes PDF string delimiters and maps unsupported characters", () => {
    expect(toPdfText("Café — “ok” 🍕")).toBe('Café - "ok" ?');
    const pdf = latin1(reportToPdf(buildReport([exp("2026-01-01", "Food", 1, "a (b) \\ c")], "ledger", { period: "all" }, NOW)));
    assertWellFormed(pdf);
    expect(pdf).toContain("a \\(b\\) \\\\ c");
  });
});
