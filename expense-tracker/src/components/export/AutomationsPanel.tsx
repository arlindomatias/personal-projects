"use client";

import { useState } from "react";
import ConfirmDialog from "@/components/ConfirmDialog";
import { useExport } from "@/context/ExportContext";
import { DEST_BY_ID, SCHEDULABLE } from "@/lib/export/destinations";
import { FORMAT_META } from "@/lib/export/render";
import { describeCadence, nextRun, relativeTime } from "@/lib/export/schedule";
import { TEMPLATE_BY_ID } from "@/lib/export/templates";
import type { Schedule } from "@/lib/export/types";
import ScheduleDialog, { BLANK_SCHEDULE, type ScheduleDraft } from "./ScheduleDialog";
import { DemoBadge, ServiceTile, StatusDot, Toggle, periodLabel, useNow } from "./primitives";

const RECIPES: (ScheduleDraft & { emoji: string; pitch: string })[] = [
  {
    emoji: "💾",
    pitch: "A full JSON backup of every expense, saved to this device every Sunday.",
    name: "Weekly backup",
    template: "ledger",
    period: "all",
    format: "json",
    destination: "download",
    frequency: "weekly",
    time: "20:00",
    weekday: 0,
    monthday: 1,
  },
  {
    emoji: "📅",
    pitch: "Last month's summary as a PDF on the 1st, ready to review or file.",
    name: "Month-end PDF",
    template: "monthly",
    period: "last-month",
    format: "pdf",
    destination: "download",
    frequency: "monthly",
    time: "09:00",
    weekday: 1,
    monthday: 1,
  },
  {
    emoji: "🧾",
    pitch: "Last year's itemised tax report, produced for you in January.",
    name: "Tax season prep",
    template: "tax",
    period: "last-year",
    format: "pdf",
    destination: "download",
    frequency: "monthly",
    time: "09:00",
    weekday: 1,
    monthday: 2,
  },
  {
    emoji: "🌙",
    pitch: "A full ledger backup to Dropbox every night.",
    name: "Nightly cloud backup",
    template: "ledger",
    period: "all",
    format: "json",
    destination: "dropbox",
    frequency: "daily",
    time: "02:00",
    weekday: 1,
    monthday: 1,
  },
  {
    emoji: "💬",
    pitch: "A Monday-morning category digest posted to your household Slack.",
    name: "Weekly money digest",
    template: "category",
    period: "this-month",
    format: "markdown",
    destination: "slack",
    frequency: "weekly",
    time: "09:00",
    weekday: 1,
    monthday: 1,
  },
];

export default function AutomationsPanel() {
  const { schedules, saveSchedule, removeSchedule, run, jobs } = useExport();
  const [editing, setEditing] = useState<ScheduleDraft | null>(null);
  const [deleting, setDeleting] = useState<Schedule | null>(null);
  const now = useNow();

  return (
    <div className="space-y-8">
      <section>
        <div className="mb-3 flex items-end justify-between gap-4">
          <div>
            <h3 className="text-base font-semibold text-slate-900">Your automations</h3>
            <p className="text-sm text-slate-500">Recurring exports that run in the background.</p>
          </div>
          <button onClick={() => setEditing(BLANK_SCHEDULE)} className="btn-primary">
            + New automation
          </button>
        </div>

        {schedules.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
            <p className="text-2xl" aria-hidden>
              ⏱
            </p>
            <p className="mt-2 text-sm font-medium text-slate-800">No automations yet</p>
            <p className="text-sm text-slate-500">Start from a recipe below, or build your own.</p>
          </div>
        ) : (
          <ul className="space-y-2">
            {schedules.map((s) => {
              const next = nextRun(s, new Date(Math.max(+now, +new Date(s.lastRunAt ?? s.createdAt))));
              const running = jobs.some((j) => j.request.scheduleId === s.id && j.status === "running");
              return (
                <li key={s.id} className={`card flex flex-wrap items-center gap-4 p-4 transition ${s.active ? "" : "opacity-60"}`}>
                  <ServiceTile id={s.destination} size={40} />
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2 font-medium text-slate-900">
                      {s.name}
                      {DEST_BY_ID[s.destination].simulated && <DemoBadge />}
                    </p>
                    <p className="text-xs text-slate-500">
                      {TEMPLATE_BY_ID[s.template].icon} {TEMPLATE_BY_ID[s.template].name} · {periodLabel(s.period)}
                      {s.categories?.length ? ` · ${s.categories.join(", ")}` : ""} · {FORMAT_META[s.format].label} →{" "}
                      {DEST_BY_ID[s.destination].name}
                    </p>
                    <p className="mt-1 text-xs text-slate-600">
                      {describeCadence(s)}
                      {s.active && <> · next {relativeTime(next, now)}</>}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    {running ? (
                      <span className="text-brand-600">Running…</span>
                    ) : s.lastStatus && s.lastRunAt ? (
                      <span className="flex items-center gap-1.5">
                        <StatusDot status={s.lastStatus} /> Last run {relativeTime(s.lastRunAt, now)}
                      </span>
                    ) : (
                      <span>Never run</span>
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => {
                        saveSchedule({ ...s, lastRunAt: new Date().toISOString() });
                        void run({ template: s.template, period: s.period, categories: s.categories, format: s.format, destination: s.destination, target: s.target, trigger: "schedule", scheduleId: s.id });
                      }}
                      disabled={running}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      Run now
                    </button>
                    <button onClick={() => setEditing(s)} className="btn-secondary px-2.5 py-1.5 text-xs">
                      Edit
                    </button>
                    <button onClick={() => setDeleting(s)} aria-label={`Delete ${s.name}`} className="icon-btn hover:text-red-600">
                      🗑
                    </button>
                    <Toggle checked={s.active} onChange={(v) => saveSchedule({ ...s, active: v, lastRunAt: v ? new Date().toISOString() : s.lastRunAt })} label={`${s.name} active`} />
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section>
        <h3 className="mb-3 text-base font-semibold text-slate-900">Recipes</h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {RECIPES.filter((r) => SCHEDULABLE.some((d) => d.id === r.destination)).map(({ emoji, pitch, ...draft }) => (
            <button
              key={draft.name}
              onClick={() => setEditing(draft)}
              className="group flex flex-col rounded-2xl border border-slate-200 bg-white p-4 text-left transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <span className="flex items-center justify-between">
                <span className="text-2xl" aria-hidden>
                  {emoji}
                </span>
                <ServiceTile id={draft.destination} size={26} />
              </span>
              <span className="mt-3 text-sm font-semibold text-slate-900">{draft.name}</span>
              <span className="mt-1 flex-1 text-xs text-slate-500">{pitch}</span>
              <span className="mt-3 text-xs font-medium text-brand-600 group-hover:underline">Use recipe →</span>
            </button>
          ))}
        </div>
      </section>

      {editing && <ScheduleDialog initial={editing} onClose={() => setEditing(null)} />}
      {deleting && (
        <ConfirmDialog
          title="Delete automation?"
          message={`“${deleting.name}” will stop running. Past exports stay in your activity history.`}
          confirmLabel="Delete"
          destructive
          onCancel={() => setDeleting(null)}
          onConfirm={() => {
            removeSchedule(deleting.id);
            setDeleting(null);
          }}
        />
      )}
    </div>
  );
}
