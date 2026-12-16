import type { Category, SortKey } from "../types";

export type TemplateId = "ledger" | "tax" | "monthly" | "category";
export type FormatId = "csv" | "json" | "pdf" | "markdown" | "html";
export type DestinationId = "download" | "email" | "link" | "sheets" | "drive" | "dropbox" | "onedrive" | "notion" | "slack";
/** Relative periods are re-evaluated at run time (important for schedules); "custom" uses explicit dates. */
export type PeriodId = "this-month" | "last-month" | "last-90-days" | "this-year" | "last-year" | "all" | "custom";

/** What to include. Shared by every template, format and destination. */
export interface ExportScope {
  period: PeriodId;
  /** YYYY-MM-DD, only used when period === "custom". "" = open-ended. */
  from?: string;
  to?: string;
  /** Empty or missing = all categories. */
  categories?: Category[];
  /** Row order for row-level tables (Full Ledger). */
  sort?: SortKey;
  /** Replace descriptions with "[hidden]". */
  redact?: boolean;
}

export interface ReportTable {
  heading: string;
  columns: string[];
  /** Column indexes that are numeric and should be right-aligned. */
  numeric?: number[];
  rows: string[][];
  footer?: string[];
}

export interface Report {
  template: TemplateId;
  title: string;
  subtitle: string;
  /** One-line human description of the filters, e.g. "Food, Bills". Empty when unfiltered. */
  scopeNote?: string;
  highlights: { label: string; value: string }[];
  tables: ReportTable[];
  notes?: string[];
  recordCount: number;
  redacted?: boolean;
}

export interface ExportRequest extends ExportScope {
  template: TemplateId;
  format: FormatId;
  destination: DestinationId;
  trigger: "manual" | "schedule";
  /** Free-form target: spreadsheet name, folder, channel... shown in history. */
  target?: string;
  /** Base filename without extension; defaults to one derived from the report. */
  filename?: string;
  scheduleId?: string;
  /** Share-link expiry option id. */
  expiry?: string;
  /** Email only: also download the file so it can be attached. */
  attach?: boolean;
}

export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export interface ExportJob {
  id: string;
  request: ExportRequest;
  status: JobStatus;
  stage: string;
  progress: number; // 0..1
  createdAt: string;
  finishedAt?: string;
  filename?: string;
  bytes?: number;
  records?: number;
  /** SHA-256 of the rendered file (absent when Web Crypto is unavailable). */
  fingerprint?: string;
  detail?: string;
  error?: string;
}

export type Frequency = "daily" | "weekly" | "monthly";

export interface Schedule {
  id: string;
  name: string;
  template: TemplateId;
  /** Never "custom": schedules always use a relative period. */
  period: Exclude<PeriodId, "custom">;
  categories?: Category[];
  format: FormatId;
  destination: DestinationId;
  /** Spreadsheet / folder the schedule writes to (used to de-duplicate sync schedules). */
  target?: string;
  frequency: Frequency;
  time: string; // HH:MM, local
  weekday: number; // 0 = Sunday, for weekly
  monthday: number; // 1..31, clamped to month length, for monthly
  active: boolean;
  createdAt: string;
  lastRunAt?: string;
  lastStatus?: JobStatus;
}

export interface Connection {
  id: DestinationId;
  account: string;
  connectedAt: string;
  folder?: string;
}

export interface ShareRecord {
  id: string;
  title: string;
  template: TemplateId;
  url: string;
  createdAt: string;
  expiresAt: string | null;
  redacted: boolean;
}
