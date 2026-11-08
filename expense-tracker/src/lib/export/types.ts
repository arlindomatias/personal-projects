import type { Category, Expense, SortKey } from "../types";

export type ExportFormat = "csv" | "json" | "pdf";

export interface ExportOptions {
  format: ExportFormat;
  /** YYYY-MM-DD or "" for open-ended */
  from: string;
  to: string;
  /** Empty array means "all categories". */
  categories: Category[];
  sort: SortKey;
  /** Base filename without extension. */
  filename: string;
}

/** Everything a serializer needs: the rows plus the context they were selected with. */
export interface ExportPayload {
  expenses: Expense[];
  options: ExportOptions;
  generatedAt: Date;
}

export interface FormatDefinition {
  id: ExportFormat;
  label: string;
  description: string;
  extension: string;
  mimeType: string;
  serialize: (payload: ExportPayload) => BlobPart;
}

/** Column order shared by every tabular format. */
export const EXPORT_COLUMNS = ["Date", "Category", "Amount", "Description"] as const;
