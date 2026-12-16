/**
 * Serverless share links.
 *
 * The report snapshot is compressed and placed in the URL *fragment*
 * (`/share#r=...`). Browsers never send the fragment to a server, so the data
 * travels only inside the link itself: no backend, no account, no upload.
 *
 * Because the link is self-contained, it cannot be revoked, and `expiresAt` is
 * honoured by the viewer page only. It is a courtesy, not access control.
 */
import type { Report, TemplateId } from "./types";

export interface SharePayload {
  v: 1;
  report: Report;
  createdAt: string;
  expiresAt: string | null;
}

const toB64Url = (bytes: Uint8Array) => {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};

const fromB64Url = (s: string) => {
  const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0));
};

async function pipe(bytes: Uint8Array, stream: CompressionStream | DecompressionStream) {
  const out = new Blob([bytes as BlobPart]).stream().pipeThrough(stream);
  return new Uint8Array(await new Response(out).arrayBuffer());
}

const canCompress = () => typeof CompressionStream !== "undefined";

/** Returns the fragment value. Prefix "z" = deflate-raw compressed, "j" = plain JSON. */
export async function encodeShare(payload: SharePayload): Promise<string> {
  const json = new TextEncoder().encode(JSON.stringify(payload));
  return canCompress() ? "z" + toB64Url(await pipe(json, new CompressionStream("deflate-raw"))) : "j" + toB64Url(json);
}

// ------------------------------------------------------------------ validation of untrusted input

const TEMPLATE_IDS: TemplateId[] = ["ledger", "tax", "monthly", "category"];
const isStr = (x: unknown): x is string => typeof x === "string";
const isStrArr = (x: unknown): x is string[] => Array.isArray(x) && x.every(isStr);
const isDate = (x: unknown) => isStr(x) && !Number.isNaN(Date.parse(x));

function isReport(x: unknown): x is Report {
  if (!x || typeof x !== "object") return false;
  const r = x as Record<string, unknown>;
  return (
    TEMPLATE_IDS.includes(r.template as TemplateId) &&
    isStr(r.title) &&
    isStr(r.subtitle) &&
    (r.scopeNote === undefined || isStr(r.scopeNote)) &&
    typeof r.recordCount === "number" &&
    Array.isArray(r.highlights) &&
    r.highlights.every((h) => h && isStr((h as Record<string, unknown>).label) && isStr((h as Record<string, unknown>).value)) &&
    Array.isArray(r.tables) &&
    r.tables.every((t) => {
      const tt = t as Record<string, unknown>;
      return (
        tt &&
        isStr(tt.heading) &&
        isStrArr(tt.columns) &&
        Array.isArray(tt.rows) &&
        tt.rows.every(isStrArr) &&
        (tt.footer === undefined || isStrArr(tt.footer)) &&
        (tt.numeric === undefined || (Array.isArray(tt.numeric) && tt.numeric.every((n) => Number.isInteger(n))))
      );
    }) &&
    (r.notes === undefined || isStrArr(r.notes))
  );
}

export async function decodeShare(fragment: string): Promise<SharePayload> {
  const kind = fragment[0];
  if (kind !== "z" && kind !== "j") throw new Error("Unrecognised share link");
  const bytes = fromB64Url(fragment.slice(1));
  const json = kind === "z" ? await pipe(bytes, new DecompressionStream("deflate-raw")) : bytes;
  const parsed: unknown = JSON.parse(new TextDecoder().decode(json));
  const p = parsed as Partial<SharePayload> | null;
  if (!p || p.v !== 1 || !isReport(p.report) || !isDate(p.createdAt) || !(p.expiresAt === null || isDate(p.expiresAt))) {
    throw new Error("Unrecognised share link");
  }
  return p as SharePayload;
}

export const shareUrl = (origin: string, fragment: string) => `${origin}/share#r=${fragment}`;

/** Practical ceiling for a scannable QR code (version 40, low error correction, byte mode). */
export const QR_MAX_CHARS = 2900;

export const EXPIRY_OPTIONS = [
  { id: "1d", label: "24 hours", ms: 864e5 },
  { id: "7d", label: "7 days", ms: 7 * 864e5 },
  { id: "30d", label: "30 days", ms: 30 * 864e5 },
  { id: "never", label: "Never", ms: null },
] as const;
