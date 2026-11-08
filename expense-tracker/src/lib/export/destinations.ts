import { SIMULATED_INTEGRATIONS } from "./features";
import type { DestinationId, FormatId } from "./types";

export interface DestinationDef {
  id: DestinationId;
  name: string;
  /** Monogram shown in the tile (deliberately not the vendor's logo). */
  mark: string;
  color: string;
  kind: "device" | "storage" | "spreadsheet" | "workspace" | "messaging" | "link" | "email";
  blurb: string;
  /** True when the delivery step is a mock-up rather than a real integration. */
  simulated: boolean;
  /** Needs an OAuth-style connection before use. */
  oauth: boolean;
  formats: FormatId[];
  scopes?: string[];
  /** Pipeline stage names after "Collecting" and "Rendering". */
  deliverySteps: (target: string) => string[];
  doneDetail: (filename: string, target: string, account?: string) => string;
}

const STORAGE_FORMATS: FormatId[] = ["csv", "pdf", "json", "markdown", "html"];

const ALL_DESTINATIONS: DestinationDef[] = [
  {
    id: "download",
    name: "This device",
    mark: "↓",
    color: "#334155",
    kind: "device",
    blurb: "Download a file straight to your computer.",
    simulated: false,
    oauth: false,
    formats: STORAGE_FORMATS,
    deliverySteps: () => ["Preparing download"],
    doneDetail: (f) => `Downloaded ${f}`,
  },
  {
    id: "link",
    name: "Share link",
    mark: "🔗",
    color: "#2a78d6",
    kind: "link",
    blurb: "A private, read-only link with optional expiry and QR code.",
    simulated: false,
    oauth: false,
    formats: ["html"],
    deliverySteps: () => ["Compressing snapshot", "Minting link"],
    doneDetail: () => "Share link created",
  },
  {
    id: "email",
    name: "Email",
    mark: "@",
    color: "#7c3aed",
    kind: "email",
    blurb: "Write an email in your own mail app, with a share link or the file to attach.",
    simulated: false,
    oauth: false,
    formats: ["pdf", "csv", "html"],
    deliverySteps: () => ["Opening your mail app"],
    doneDetail: (f, to) => `Drafted an email${to ? ` to ${to}` : ""}${f ? ` with ${f} to attach` : ""}`,
  },
  {
    id: "sheets",
    name: "Google Sheets",
    mark: "S",
    color: "#188038",
    kind: "spreadsheet",
    blurb: "Write rows into a spreadsheet and keep it in sync.",
    simulated: true,
    oauth: true,
    formats: ["csv"],
    scopes: ["See, edit, create and delete spreadsheets that Spendwise creates", "See your email address"],
    deliverySteps: (sheet) => ["Mapping columns", `Writing rows to “${sheet}”`, "Applying formatting"],
    doneDetail: (_f, sheet) => `Synced to spreadsheet “${sheet}”`,
  },
  {
    id: "drive",
    name: "Google Drive",
    mark: "D",
    color: "#1a73e8",
    kind: "storage",
    blurb: "Save reports to a folder in your Drive.",
    simulated: true,
    oauth: true,
    formats: STORAGE_FORMATS,
    scopes: ["See and upload files that Spendwise creates in your Drive"],
    deliverySteps: (folder) => ["Authenticating", `Uploading to ${folder}`, "Verifying checksum"],
    doneDetail: (f, folder) => `Saved to Drive ${folder}/${f}`,
  },
  {
    id: "dropbox",
    name: "Dropbox",
    mark: "Db",
    color: "#0061fe",
    kind: "storage",
    blurb: "Back up to an app folder in Dropbox.",
    simulated: true,
    oauth: true,
    formats: STORAGE_FORMATS,
    scopes: ["Read and write files in Apps/Spendwise"],
    deliverySteps: (folder) => ["Authenticating", `Uploading to ${folder}`, "Verifying checksum"],
    doneDetail: (f, folder) => `Saved to Dropbox ${folder}/${f}`,
  },
  {
    id: "onedrive",
    name: "OneDrive",
    mark: "1D",
    color: "#0364b8",
    kind: "storage",
    blurb: "Sync reports to OneDrive for personal or work accounts.",
    simulated: true,
    oauth: true,
    formats: STORAGE_FORMATS,
    scopes: ["Have full access to the Spendwise app folder", "Maintain access to data you have given it access to"],
    deliverySteps: (folder) => ["Authenticating", `Uploading to ${folder}`, "Verifying checksum"],
    doneDetail: (f, folder) => `Saved to OneDrive ${folder}/${f}`,
  },
  {
    id: "notion",
    name: "Notion",
    mark: "N",
    color: "#111827",
    kind: "workspace",
    blurb: "Publish a report page into a Notion workspace.",
    simulated: true,
    oauth: true,
    formats: ["markdown"],
    scopes: ["Insert content into pages you choose", "Read basic workspace info"],
    deliverySteps: (page) => ["Converting to blocks", `Creating page in ${page}`],
    doneDetail: (_f, page) => `Published a page in ${page}`,
  },
  {
    id: "slack",
    name: "Slack",
    mark: "#",
    color: "#611f69",
    kind: "messaging",
    blurb: "Post a summary digest to a channel.",
    simulated: true,
    oauth: true,
    formats: ["markdown"],
    scopes: ["Post messages as Spendwise", "View basic channel info"],
    deliverySteps: (ch) => ["Formatting digest", `Posting to ${ch}`],
    doneDetail: (_f, ch) => `Posted digest to ${ch}`,
  },
];

/** Destinations visible in this build. Simulated ones are behind a feature flag. */
export const DESTINATIONS = ALL_DESTINATIONS.filter((d) => !d.simulated || SIMULATED_INTEGRATIONS);

/** Lookup includes every destination so history entries from a flag-enabled session still render. */
export const DEST_BY_ID = Object.fromEntries(ALL_DESTINATIONS.map((d) => [d.id, d])) as Record<DestinationId, DestinationDef>;

/** Destinations an automation can deliver to without a person present. */
export const SCHEDULABLE = DESTINATIONS.filter((d) => d.id !== "link" && d.id !== "email");

/** Destinations whose successful full-ledger export counts as a backup. */
export const BACKUP_DESTINATIONS: DestinationId[] = ["download", "drive", "dropbox", "onedrive", "sheets"];

export function defaultTarget(id: DestinationId, folder?: string): string {
  switch (id) {
    case "sheets":
      return "Spendwise Expenses";
    case "drive":
    case "onedrive":
      return folder || "/Spendwise";
    case "dropbox":
      return folder || "/Apps/Spendwise";
    case "notion":
      return "Finance";
    case "slack":
      return "#finances";
    default:
      return "";
  }
}
