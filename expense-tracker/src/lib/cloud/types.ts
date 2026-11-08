export type TemplateId = "ledger" | "tax" | "monthly" | "category";
export type FormatId = "csv" | "json" | "markdown" | "html";
export type DestinationId = "download" | "email" | "sheets" | "drive" | "dropbox" | "onedrive" | "notion" | "slack" | "link";
export type PeriodId = "this-month" | "last-month" | "this-year" | "last-year" | "all";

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
  highlights: { label: string; value: string }[];
  tables: ReportTable[];
  notes?: string[];
  recordCount: number;
  redacted?: boolean;
}

export interface ExportRequest {
  template: TemplateId;
  period: PeriodId;
  format: FormatId;
  destination: DestinationId;
  trigger: "manual" | "schedule";
  redact?: boolean;
  /** Email recipients. */
  recipients?: string[];
  /** Free-form target: spreadsheet name, folder, channel... shown in history. */
  target?: string;
  scheduleId?: string;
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
  /** SHA-256 of the rendered file, so a recipient can verify what they got. */
  fingerprint?: string;
  detail?: string;
  error?: string;
}

export type Frequency = "daily" | "weekly" | "monthly";

export interface Schedule {
  id: string;
  name: string;
  template: TemplateId;
  period: PeriodId;
  format: FormatId;
  destination: DestinationId;
  frequency: Frequency;
  time: string; // HH:MM, local
  weekday: number; // 0 = Sunday, for weekly
  monthday: number; // 1..31, clamped to month length, for monthly
  recipients?: string[];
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
