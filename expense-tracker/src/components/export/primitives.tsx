"use client";

import { useEffect, useMemo, useState } from "react";
import qrcode from "qrcode-generator";
import { DEST_BY_ID } from "@/lib/export/destinations";
import { PERIODS } from "@/lib/export/scope";
import type { DestinationId, JobStatus } from "@/lib/export/types";

export function ServiceTile({ id, size = 40 }: { id: DestinationId; size?: number }) {
  const d = DEST_BY_ID[id];
  return (
    <span
      aria-hidden
      className="inline-flex shrink-0 items-center justify-center rounded-xl font-bold text-white shadow-sm ring-1 ring-black/5"
      style={{ width: size, height: size, backgroundColor: d.color, fontSize: size * (d.mark.length > 1 ? 0.34 : 0.42) }}
    >
      {d.mark}
    </span>
  );
}

export function DemoBadge({ className = "" }: { className?: string }) {
  return (
    <span
      title="This integration is a simulated mock-up: nothing is sent to the real service."
      className={`inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700 ring-1 ring-amber-200 ${className}`}
    >
      Demo
    </span>
  );
}

export function LiveBadge({ className = "" }: { className?: string }) {
  return (
    <span
      title="Fully functional in this build."
      className={`inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700 ring-1 ring-emerald-200 ${className}`}
    >
      Live
    </span>
  );
}

export function StatusDot({ status }: { status: JobStatus }) {
  const map: Record<JobStatus, string> = {
    queued: "bg-slate-300",
    running: "bg-brand-500 animate-pulse",
    succeeded: "bg-emerald-500",
    failed: "bg-red-500",
  };
  return <span aria-label={status} className={`inline-block h-2 w-2 shrink-0 rounded-full ${map[status]}`} />;
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg className={`animate-spin ${className}`} viewBox="0 0 24 24" fill="none" aria-hidden>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition ${checked ? "bg-brand-500" : "bg-slate-300"}`}
    >
      <span className={`inline-block h-5 w-5 transform rounded-full bg-white shadow transition ${checked ? "translate-x-5" : "translate-x-0.5"}`} />
    </button>
  );
}

/** Renders a QR code as crisp SVG rects. Returns null when the text is too long to encode. */
export function QRCode({ text, size = 200 }: { text: string; size?: number }) {
  const matrix = useMemo(() => {
    try {
      const qr = qrcode(0, "L");
      qr.addData(text, "Byte");
      qr.make();
      const n = qr.getModuleCount();
      return { n, dark: (r: number, c: number) => qr.isDark(r, c) };
    } catch {
      return null;
    }
  }, [text]);
  if (!matrix) return null;
  const quiet = 4;
  const dim = matrix.n + quiet * 2;
  let path = "";
  for (let r = 0; r < matrix.n; r++)
    for (let c = 0; c < matrix.n; c++) if (matrix.dark(r, c)) path += `M${c + quiet} ${r + quiet}h1v1h-1z`;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${dim} ${dim}`} shapeRendering="crispEdges" role="img" aria-label="QR code for the share link">
      <rect width={dim} height={dim} fill="#fff" />
      <path d={path} fill="#0f172a" />
    </svg>
  );
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/** Re-render every 30s so relative timestamps stay fresh. */
export function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 30_000);
    return () => clearInterval(t);
  }, []);
  return now;
}

export const periodLabel = (id: string) => PERIODS.find((p) => p.id === id)?.label ?? id;
