"use client";

import { useState } from "react";
import ConfirmDialog from "@/components/ConfirmDialog";
import { isBackup, useExport } from "@/context/ExportContext";
import { useToast } from "@/context/ToastContext";
import { DEST_BY_ID } from "@/lib/export/destinations";
import { formatBytes } from "@/lib/export/render";
import { relativeTime } from "@/lib/export/schedule";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import type { ExportJob } from "@/lib/export/types";
import { DemoBadge, ServiceTile, StatusDot, copyText, periodLabel, useNow } from "./primitives";

type ActivityFilter = "all" | "succeeded" | "failed" | "schedule";

export default function ActivityPanel() {
  const { jobs, run, clearHistory, sync } = useExport();
  const { toast } = useToast();
  const [filter, setFilter] = useState<ActivityFilter>("all");
  const [confirmClear, setConfirmClear] = useState(false);
  const now = useNow();

  const shown = jobs.filter((j) =>
    filter === "all" ? true : filter === "schedule" ? j.request.trigger === "schedule" : j.status === filter,
  );

  const rerun = (j: ExportJob) => {
    const { trigger: _trigger, scheduleId: _scheduleId, ...rest } = j.request;
    void run({ ...rest, trigger: "manual" });
  };

  return (
    <div className="space-y-4">
      {sync.state === "pending" && sync.lastBackupAt && (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <span aria-hidden>⚠️</span>
          <span className="flex-1">
            {sync.pendingChanges
              ? `${sync.pendingChanges} expense${sync.pendingChanges === 1 ? " was" : "s were"} added or edited`
              : "Expenses were deleted"}{" "}
            since your last full backup ({relativeTime(sync.lastBackupAt, now)}).
          </span>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
          {(["all", "succeeded", "failed", "schedule"] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              aria-pressed={filter === f}
              className={`rounded-md px-3 py-1 text-xs font-medium capitalize transition ${filter === f ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}
            >
              {f === "schedule" ? "Automated" : f}
            </button>
          ))}
        </div>
        {jobs.length > 0 && (
          <button onClick={() => setConfirmClear(true)} className="text-xs font-medium text-slate-500 hover:text-red-600">
            Clear history
          </button>
        )}
      </div>

      {shown.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
          {jobs.length ? "No exports match this filter." : "Nothing exported yet. Your export history will appear here."}
        </div>
      ) : (
        <ol className="relative space-y-3 border-l border-slate-200 pl-6">
          {shown.map((j) => {
            const d = DEST_BY_ID[j.request.destination];
            return (
              <li key={j.id} className="relative">
                <span className="absolute -left-[1.95rem] top-4 flex h-3 w-3 items-center justify-center rounded-full bg-white ring-4 ring-slate-50">
                  <StatusDot status={j.status} />
                </span>
                <div className="card flex flex-wrap items-start gap-3 p-4">
                  <ServiceTile id={d.id} size={36} />
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-slate-900">
                      {TEMPLATE_BY_ID[j.request.template].name} → {d.name}
                      {isBackup(j) && <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-700">Backup</span>}
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${
                          j.request.trigger === "schedule" ? "bg-violet-50 text-violet-700" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {j.request.trigger === "schedule" ? "Automated" : "Manual"}
                      </span>
                      {d.simulated && <DemoBadge />}
                    </p>
                    <p className={`mt-0.5 text-xs ${j.status === "failed" ? "text-red-600" : "text-slate-600"}`}>
                      {j.status === "failed" ? j.error : j.status === "succeeded" ? j.detail : j.stage}
                    </p>
                    <p className="mt-1.5 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-400">
                      <time dateTime={j.createdAt} title={new Date(j.createdAt).toLocaleString()}>
                        {relativeTime(j.createdAt, now)}
                      </time>
                      <span>
                        {periodLabel(j.request.period)}
                        {j.request.categories?.length ? ` · ${j.request.categories.join(", ")}` : ""}
                      </span>
                      {j.records !== undefined && <span>{j.records.toLocaleString("en-US")} records</span>}
                      {j.bytes !== undefined && <span>{j.request.destination === "link" ? `${j.bytes.toLocaleString("en-US")}-char link` : formatBytes(j.bytes)}</span>}
                      {j.fingerprint && (
                        <button
                          onClick={async () => toast((await copyText(j.fingerprint!)) ? "SHA-256 fingerprint copied" : "Clipboard unavailable")}
                          title={`SHA-256 ${j.fingerprint}\nClick to copy. Recipients can hash the file to confirm it hasn't been altered.`}
                          className="font-mono hover:text-slate-700"
                        >
                          sha256:{j.fingerprint.slice(0, 10)}
                        </button>
                      )}
                    </p>
                  </div>
                  {(j.status === "succeeded" || j.status === "failed") && j.request.destination !== "email" && j.request.destination !== "link" && (
                    <button onClick={() => rerun(j)} className="btn-secondary px-2.5 py-1.5 text-xs">
                      {j.status === "failed" ? "Retry" : "Run again"}
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      )}

      {confirmClear && (
        <ConfirmDialog
          title="Clear export history?"
          message="This removes the activity log on this device. Files you already exported aren't affected."
          confirmLabel="Clear"
          destructive
          onCancel={() => setConfirmClear(false)}
          onConfirm={() => {
            clearHistory();
            setConfirmClear(false);
          }}
        />
      )}
    </div>
  );
}
