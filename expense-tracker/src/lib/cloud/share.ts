/**
 * Serverless share links.
 *
 * The report snapshot is compressed and placed in the URL *fragment*
 * (`/share#r=...`). Browsers never send the fragment to a server, so the data
 * travels only inside the link itself: no backend, no account, no upload.
 */
import type { Report } from "./types";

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

export async function decodeShare(fragment: string): Promise<SharePayload> {
  const kind = fragment[0];
  const bytes = fromB64Url(fragment.slice(1));
  const json = kind === "z" ? await pipe(bytes, new DecompressionStream("deflate-raw")) : bytes;
  const parsed = JSON.parse(new TextDecoder().decode(json)) as SharePayload;
  if (parsed?.v !== 1 || !parsed.report?.tables) throw new Error("Unrecognised share link");
  return parsed;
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
