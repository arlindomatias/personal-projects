import type { Expense } from "../types";
import { toCSV, toJSON, toPDF } from "./serializers";
import { sanitizeFilename, selectForExport } from "./selection";
import type { ExportFormat, ExportOptions, FormatDefinition } from "./types";

export * from "./types";
export * from "./selection";

export const FORMATS: Record<ExportFormat, FormatDefinition> = {
  csv: {
    id: "csv",
    label: "CSV",
    description: "Spreadsheet-ready. Opens in Excel, Numbers, Google Sheets.",
    extension: "csv",
    mimeType: "text/csv;charset=utf-8",
    serialize: toCSV,
  },
  json: {
    id: "json",
    label: "JSON",
    description: "Structured data with metadata. Ideal for scripts and integrations.",
    extension: "json",
    mimeType: "application/json",
    serialize: toJSON,
  },
  pdf: {
    id: "pdf",
    label: "PDF",
    description: "Formatted, paginated report with totals. Ready to print or share.",
    extension: "pdf",
    mimeType: "application/pdf",
    serialize: (p) => toPDF(p) as BlobPart,
  },
};

export interface ExportResult {
  filename: string;
  count: number;
  bytes: number;
}

/** Build the file for the given options and hand it to the browser as a download. */
export function runExport(all: Expense[], options: ExportOptions): ExportResult {
  const def = FORMATS[options.format];
  const expenses = selectForExport(all, options);
  const blob = new Blob([def.serialize({ expenses, options, generatedAt: new Date() })], { type: def.mimeType });
  const filename = `${sanitizeFilename(options.filename) || "expenses"}.${def.extension}`;

  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);

  return { filename, count: expenses.length, bytes: blob.size };
}
