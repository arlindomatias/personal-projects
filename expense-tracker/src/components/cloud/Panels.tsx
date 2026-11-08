"use client";

import { useEffect, useState } from "react";
import ConfirmDialog from "@/components/ConfirmDialog";
import { useCloud } from "@/context/CloudContext";
import { useToast } from "@/context/ToastContext";
import { DESTINATIONS, DEST_BY_ID } from "@/lib/cloud/destinations";
import { FORMAT_META, formatBytes } from "@/lib/cloud/render";
import { describeCadence, nextRun, relativeTime } from "@/lib/cloud/schedule";
import { QR_MAX_CHARS } from "@/lib/cloud/share";
import { PERIODS, TEMPLATE_BY_ID } from "@/lib/cloud/templates";
import type { DestinationId, ExportJob, Schedule } from "@/lib/cloud/types";
import ConnectDialog from "./ConnectDialog";
import ScheduleDialog, { BLANK_SCHEDULE, type ScheduleDraft } from "./ScheduleDialog";
import { DemoBadge, LiveBadge, QRCode, ServiceTile, StatusDot, Toggle, copyText } from "./primitives";

/** Re-render every 30s so relative timestamps stay fresh. */
function useNow() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 30_000);
    return () => clearInterval(t);
  }, []);
  return now;
}

const periodLabel = (id: string) => PERIODS.find((p) => p.id === id)?.label ?? id;

/* ====================================================================== Automations */

const RECIPES: (ScheduleDraft & { emoji: string; pitch: string })[] = [
  {
    emoji: "🌙",
    pitch: "A full ledger backup to Dropbox every night. Set it and forget it.",
    name: "Nightly backup",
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
    emoji: "📬",
    pitch: "Last month's summary lands in your inbox on the 1st.",
    name: "Month-end close",
    template: "monthly",
    period: "last-month",
    format: "html",
    destination: "email",
    frequency: "monthly",
    time: "08:00",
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
  {
    emoji: "🧾",
    pitch: "Last year's itemised tax report saved to Drive every January.",
    name: "Tax season prep",
    template: "tax",
    period: "last-year",
    format: "csv",
    destination: "drive",
    frequency: "monthly",
    time: "09:00",
    weekday: 1,
    monthday: 2,
  },
];

export function AutomationsPanel() {
  const { schedules, saveSchedule, removeSchedule, run, jobs } = useCloud();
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
                      {TEMPLATE_BY_ID[s.template].icon} {TEMPLATE_BY_ID[s.template].name} · {periodLabel(s.period)} · {FORMAT_META[s.format].label} →{" "}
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
                        void run({ template: s.template, period: s.period, format: s.format, destination: s.destination, recipients: s.recipients, trigger: "schedule", scheduleId: s.id });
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
          {RECIPES.map(({ emoji, pitch, ...draft }) => (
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

/* ====================================================================== Activity */

type ActivityFilter = "all" | "succeeded" | "failed" | "schedule";

export function ActivityPanel() {
  const { jobs, run, clearHistory, sync } = useCloud();
  const { toast } = useToast();
  const [filter, setFilter] = useState<ActivityFilter>("all");
  const [confirmClear, setConfirmClear] = useState(false);
  const now = useNow();

  const shown = jobs.filter((j) =>
    filter === "all" ? true : filter === "schedule" ? j.request.trigger === "schedule" : j.status === filter,
  );

  const rerun = (j: ExportJob) => {
    const { template, period, format, destination, recipients, target, redact } = j.request;
    void run({ template, period, format, destination, recipients, target, redact, trigger: "manual" });
  };

  return (
    <div className="space-y-4">
      {sync.lastBackupAt && sync.pendingChanges > 0 && (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <span aria-hidden>⚠️</span>
          <span className="flex-1">
            {sync.pendingChanges} expense{sync.pendingChanges === 1 ? " was" : "s were"} added or edited since your last cloud backup ({relativeTime(sync.lastBackupAt, now)}).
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
                      <span>{periodLabel(j.request.period)}</span>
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
                  {(j.status === "succeeded" || j.status === "failed") && j.request.destination !== "email" && (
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

/* ====================================================================== Shared links */

export function SharedLinksPanel({ onCreate }: { onCreate: () => void }) {
  const { shares, forgetShare } = useCloud();
  const { toast } = useToast();
  const [qrFor, setQrFor] = useState<string | null>(null);
  const now = useNow();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-gradient-to-r from-brand-50 to-violet-50 px-4 py-3">
        <p className="flex items-center gap-2 text-sm text-slate-700">
          <LiveBadge /> Links carry their own data in the URL fragment. Nothing is uploaded, so there&apos;s no server to leak from.
        </p>
        <button onClick={onCreate} className="btn-primary px-3 py-1.5 text-xs">
          + New link
        </button>
      </div>

      {shares.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
          No shared links yet. Pick <b>Share link</b> as a destination to create one.
        </div>
      ) : (
        <ul className="space-y-2">
          {shares.map((s) => {
            const expired = s.expiresAt !== null && new Date(s.expiresAt) < now;
            return (
              <li key={s.id} className="card p-4">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="text-xl" aria-hidden>
                    {TEMPLATE_BY_ID[s.template].icon}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">{s.title}</p>
                    <p className="text-xs text-slate-500">
                      Created {relativeTime(s.createdAt, now)} ·{" "}
                      {expired ? (
                        <span className="font-medium text-red-600">Expired</span>
                      ) : s.expiresAt ? (
                        <span>expires {relativeTime(s.expiresAt, now)}</span>
                      ) : (
                        "never expires"
                      )}
                      {s.redacted && " · descriptions hidden"}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    <button
                      onClick={async () => toast((await copyText(s.url)) ? "Link copied" : "Clipboard unavailable")}
                      disabled={expired}
                      className="btn-secondary px-2.5 py-1.5 text-xs"
                    >
                      Copy
                    </button>
                    <a href={s.url} target="_blank" rel="noreferrer" className="btn-secondary px-2.5 py-1.5 text-xs">
                      Open ↗
                    </a>
                    <button onClick={() => setQrFor(qrFor === s.id ? null : s.id)} className="btn-secondary px-2.5 py-1.5 text-xs" aria-expanded={qrFor === s.id}>
                      QR
                    </button>
                    <button onClick={() => forgetShare(s.id)} className="icon-btn hover:text-red-600" aria-label="Remove from list" title="Remove from this list">
                      ×
                    </button>
                  </div>
                </div>
                {qrFor === s.id && (
                  <div className="mt-3 flex justify-center border-t border-slate-100 pt-3">
                    {s.url.length <= QR_MAX_CHARS ? (
                      <QRCode text={s.url} size={180} />
                    ) : (
                      <p className="py-4 text-xs text-slate-500">This snapshot is too large for a QR code.</p>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <p className="text-xs text-slate-400">
        Removing a link here only forgets it on this device. Because the data lives in the link, anyone who already has it can open it until it expires.
      </p>
    </div>
  );
}

/* ====================================================================== Integrations */

export function IntegrationsPanel() {
  const { connection, disconnect, jobs } = useCloud();
  const [connecting, setConnecting] = useState<DestinationId | null>(null);
  const [confirm, setConfirm] = useState<DestinationId | null>(null);
  const now = useNow();
  const groups: { title: string; kinds: string[] }[] = [
    { title: "Cloud storage", kinds: ["storage"] },
    { title: "Spreadsheets & workspaces", kinds: ["spreadsheet", "workspace"] },
    { title: "Messaging", kinds: ["messaging", "email"] },
    { title: "Built in", kinds: ["device", "link"] },
  ];

  return (
    <div className="space-y-8">
      {groups.map((g) => (
        <section key={g.title}>
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">{g.title}</h3>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {DESTINATIONS.filter((d) => g.kinds.includes(d.kind)).map((d) => {
              const c = connection(d.id);
              const last = jobs.find((j) => j.request.destination === d.id && j.status === "succeeded");
              return (
                <div key={d.id} className="card flex flex-col p-4">
                  <div className="flex items-start gap-3">
                    <ServiceTile id={d.id} size={44} />
                    <div className="min-w-0 flex-1">
                      <p className="flex items-center gap-2 font-semibold text-slate-900">
                        {d.name} {d.simulated ? <DemoBadge /> : <LiveBadge />}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">{d.blurb}</p>
                    </div>
                  </div>
                  <div className="mt-4 flex flex-1 items-end justify-between gap-2 border-t border-slate-100 pt-3">
                    <div className="min-w-0 text-xs">
                      {d.oauth ? (
                        c ? (
                          <>
                            <p className="flex items-center gap-1.5 font-medium text-emerald-700">
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Connected
                            </p>
                            <p className="truncate text-slate-500">
                              {c.account}
                              {c.folder ? ` · ${c.folder}` : ""}
                            </p>
                          </>
                        ) : (
                          <p className="text-slate-400">Not connected</p>
                        )
                      ) : (
                        <p className="text-slate-500">Always available</p>
                      )}
                      {last && <p className="mt-0.5 text-slate-400">Last used {relativeTime(last.finishedAt!, now)}</p>}
                    </div>
                    {d.oauth &&
                      (c ? (
                        <button onClick={() => setConfirm(d.id)} className="btn-secondary px-3 py-1.5 text-xs">
                          Disconnect
                        </button>
                      ) : (
                        <button onClick={() => setConnecting(d.id)} className="btn-primary px-3 py-1.5 text-xs">
                          Connect
                        </button>
                      ))}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ))}

      {connecting && <ConnectDialog id={connecting} onClose={() => setConnecting(null)} />}
      {confirm && (
        <ConfirmDialog
          title={`Disconnect ${DEST_BY_ID[confirm].name}?`}
          message="Automations that deliver here will fail until you reconnect."
          confirmLabel="Disconnect"
          destructive
          onCancel={() => setConfirm(null)}
          onConfirm={() => {
            disconnect(confirm);
            setConfirm(null);
          }}
        />
      )}
    </div>
  );
}
