import { CATEGORIES } from "../types";
import { formatCurrency, formatDate } from "../format";
import { EXPORT_COLUMNS, type ExportPayload } from "./types";
import { buildPdf } from "./pdf";
import { describeSelection, summarize } from "./selection";

// ---------------------------------------------------------------- CSV

function csvCell(value: string | number): string {
  let s = String(value);
  // Neutralise spreadsheet formula injection in free-text cells.
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function toCSV({ expenses }: ExportPayload): string {
  const rows = expenses.map((e) => [e.date, e.category, e.amount.toFixed(2), e.description]);
  // BOM so Excel detects UTF-8.
  return "﻿" + [[...EXPORT_COLUMNS], ...rows].map((r) => r.map(csvCell).join(",")).join("\r\n");
}

// ---------------------------------------------------------------- JSON

export function toJSON({ expenses, options, generatedAt }: ExportPayload): string {
  const s = summarize(expenses);
  return JSON.stringify(
    {
      meta: {
        generatedAt: generatedAt.toISOString(),
        filters: {
          from: options.from || null,
          to: options.to || null,
          categories: options.categories.length ? options.categories : [...CATEGORIES],
          sort: options.sort,
        },
        recordCount: s.count,
        totalAmount: s.total,
        currency: "USD",
      },
      expenses: expenses.map((e) => ({
        date: e.date,
        category: e.category,
        amount: e.amount,
        description: e.description,
      })),
    },
    null,
    2,
  );
}

// ---------------------------------------------------------------- PDF

export function toPDF({ expenses, options, generatedAt }: ExportPayload): Uint8Array {
  const s = summarize(expenses);
  return buildPdf({
    title: "Expense Report",
    subtitle: [
      `Generated ${generatedAt.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}`,
      describeSelection(options),
    ],
    columns: [
      { label: "Date", width: 80 },
      { label: "Category", width: 95 },
      { label: "Description", width: 247 },
      { label: "Amount", width: 90, align: "right" },
    ],
    rows: expenses.map((e) => [formatDate(e.date), e.category, e.description, formatCurrency(e.amount)]),
    totals: [`${s.count} record${s.count === 1 ? "" : "s"}`, "", "", formatCurrency(s.total)],
  });
}
