"use client";

import Link from "next/link";
import { useState } from "react";
import { useExport } from "@/context/ExportContext";
import { DEST_BY_ID } from "@/lib/export/destinations";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import { ServiceTile } from "./primitives";

/**
 * Floating "background activity" panel, like an upload manager. Shows jobs
 * that are running or finished in the last few seconds, on every page.
 */
export default function JobTray() {
  const { activeJobs: recent } = useExport();
  const [collapsed, setCollapsed] = useState(false);
  if (!recent.length) return null;
  const running = recent.filter((j) => j.status === "running" || j.status === "queued").length;

  return (
    <div className="fixed bottom-4 left-4 z-[55] w-[min(22rem,calc(100vw-2rem))] animate-slide-up overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
      <button
        onClick={() => setCollapsed((c) => !c)}
        aria-expanded={!collapsed}
        className="flex w-full items-center justify-between bg-slate-900 px-4 py-2.5 text-left text-sm font-medium text-white"
      >
        <span>{running ? `${running} export${running === 1 ? "" : "s"} in progress` : "Exports complete"}</span>
        <span aria-hidden className={`transition ${collapsed ? "rotate-180" : ""}`}>
          ▾
        </span>
      </button>
      {!collapsed && (
        <ul className="max-h-64 divide-y divide-slate-100 overflow-y-auto" aria-live="polite">
          {recent.map((j) => (
            <li key={j.id} className="flex items-center gap-3 px-4 py-3">
              <ServiceTile id={j.request.destination} size={30} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-800">
                  {TEMPLATE_BY_ID[j.request.template].name} → {DEST_BY_ID[j.request.destination].name}
                </p>
                <p className={`truncate text-xs ${j.status === "failed" ? "text-red-600" : "text-slate-500"}`}>
                  {j.status === "failed" ? j.error : j.status === "succeeded" ? j.detail : j.stage}
                </p>
                {(j.status === "running" || j.status === "queued") && (
                  <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full bg-brand-500 transition-[width] duration-500" style={{ width: `${Math.max(6, j.progress * 100)}%` }} />
                  </div>
                )}
              </div>
              <span aria-hidden className="text-sm">
                {j.status === "succeeded" ? "✅" : j.status === "failed" ? "⚠️" : ""}
              </span>
            </li>
          ))}
          <li className="px-4 py-2 text-right">
            <Link href="/exports#activity" className="text-xs font-medium text-brand-600 hover:underline">
              View activity →
            </Link>
          </li>
        </ul>
      )}
    </div>
  );
}
