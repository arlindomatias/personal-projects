"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useExport } from "@/context/ExportContext";
import { useExpenses } from "@/context/ExpenseContext";
import { DEST_BY_ID } from "@/lib/export/destinations";
import { SIMULATED_INTEGRATIONS } from "@/lib/export/features";
import { relativeTime } from "@/lib/export/schedule";
import { periodRange } from "@/lib/export/scope";
import type { DestinationId } from "@/lib/export/types";
import ActivityPanel from "@/components/export/ActivityPanel";
import AutomationsPanel from "@/components/export/AutomationsPanel";
import ExportComposer from "@/components/export/ExportComposer";
import IntegrationsPanel from "@/components/export/IntegrationsPanel";
import ShareDialog from "@/components/export/ShareDialog";
import SharedLinksPanel from "@/components/export/SharedLinksPanel";
import { ServiceTile, Spinner } from "@/components/export/primitives";
import { EmptyState, LoadError, Skeleton } from "@/components/States";

const ALL_TABS = [
  { id: "export", label: "Export & share" },
  { id: "automations", label: "Automations" },
  { id: "activity", label: "Activity" },
  { id: "links", label: "Shared links" },
  { id: "integrations", label: "Integrations" },
] as const;
type TabId = (typeof ALL_TABS)[number]["id"];
const TABS = ALL_TABS.filter((t) => t.id !== "integrations" || SIMULATED_INTEGRATIONS);

const CLOUD_BACKUP_TARGETS: DestinationId[] = ["dropbox", "drive", "onedrive"];

export default function ExportHubPage() {
  const { status, expenses } = useExpenses();
  const hub = useExport();
  const [tab, setTab] = useState<TabId>("export");
  const [sharing, setSharing] = useState(false);
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  // Hash-based tabs so links like /exports#activity (from the navbar pill) land on the right panel.
  useEffect(() => {
    const read = () => {
      const h = window.location.hash.slice(1) as TabId;
      if (TABS.some((t) => t.id === h)) setTab(h);
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  const select = (id: TabId, focus = false) => {
    setTab(id);
    history.replaceState(null, "", `#${id}`);
    if (focus) tabRefs.current[id]?.focus();
  };
  // WAI-ARIA tabs pattern: arrow keys move between tabs, Home/End jump to the ends.
  const onTabKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = TABS.findIndex((t) => t.id === tab);
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    select(TABS[(next + TABS.length) % TABS.length].id, true);
  };

  // "Back up now" = full, unfiltered ledger as JSON, to a connected cloud drive if any, else this device.
  const backupTarget: DestinationId = (SIMULATED_INTEGRATIONS && CLOUD_BACKUP_TARGETS.find((d) => hub.connection(d))) || "download";
  const backingUp = hub.activeJobs.some((j) => j.status === "running" && j.request.template === "ledger" && j.request.period === "all");
  const backUpNow = () => void hub.run({ template: "ledger", period: "all", format: "json", destination: backupTarget, trigger: "manual" });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">Export Hub</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Share & export</h1>
          <p className="mt-1 text-sm text-slate-500">Build reports, share read-only snapshots, and put backups on a schedule.</p>
        </div>
        {hub.ready && status === "ready" && expenses.length > 0 && <SyncCard onBackUp={backUpNow} busy={backingUp} target={backupTarget} />}
      </div>

      {SIMULATED_INTEGRATIONS && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900">
          <span aria-hidden>🧪</span>
          <p>
            <b>Simulated integrations are enabled.</b> Google, Dropbox, OneDrive, Notion and Slack are mock-ups marked
            <span className="mx-1 rounded bg-amber-100 px-1 font-semibold">DEMO</span>: nothing is sent to those services.
          </p>
        </div>
      )}

      <div role="tablist" aria-label="Export hub sections" onKeyDown={onTabKey} className="flex gap-1 overflow-x-auto border-b border-slate-200">
        {TABS.map((t) => {
          const count =
            t.id === "automations" ? hub.schedules.filter((s) => s.active).length : t.id === "links" ? hub.shares.length : t.id === "integrations" ? hub.connections.length : 0;
          return (
            <button
              key={t.id}
              ref={(el) => {
                tabRefs.current[t.id] = el;
              }}
              id={`tab-${t.id}`}
              role="tab"
              aria-selected={tab === t.id}
              aria-controls={`panel-${t.id}`}
              tabIndex={tab === t.id ? 0 : -1}
              onClick={() => select(t.id)}
              className={`-mb-px flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition ${
                tab === t.id ? "border-brand-500 text-slate-900" : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              {t.label}
              {count > 0 && <span className="rounded-full bg-slate-100 px-1.5 text-[11px] tabular-nums text-slate-600">{count}</span>}
              {t.id === "activity" && hub.activeJobs.some((j) => j.status === "running") && <Spinner className="h-3 w-3 text-brand-500" />}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {status === "loading" && <Skeleton className="h-96" />}
        {status === "error" && <LoadError />}
        {status === "ready" &&
          (tab === "export" ? (
            expenses.length === 0 ? (
              <EmptyState title="Nothing to export yet" message="Add some expenses (or load the sample data) and come back to share them." />
            ) : (
              <ExportComposer />
            )
          ) : tab === "automations" ? (
            <AutomationsPanel />
          ) : tab === "activity" ? (
            <ActivityPanel />
          ) : tab === "links" ? (
            <SharedLinksPanel onCreate={() => setSharing(true)} />
          ) : (
            <IntegrationsPanel />
          ))}
      </div>

      {sharing && (
        <ShareDialog
          template="monthly"
          scope={{ period: "this-year" }}
          periodLabel={periodRange({ period: "this-year" }).label}
          onClose={() => setSharing(false)}
        />
      )}
    </div>
  );
}

function SyncCard({ onBackUp, busy, target }: { onBackUp: () => void; busy: boolean; target: DestinationId }) {
  const { sync, online } = useExport();
  const tone =
    sync.state === "synced" ? "from-emerald-50 ring-emerald-200" : sync.state === "syncing" ? "from-brand-50 ring-brand-100" : "from-amber-50 ring-amber-200";
  const headline = {
    syncing: "Exporting in the background…",
    offline: "You're offline: cloud exports will resume when you reconnect",
    never: "No full backup yet",
    pending: sync.pendingChanges
      ? `${sync.pendingChanges} change${sync.pendingChanges === 1 ? "" : "s"} since your last backup`
      : "Expenses deleted since your last backup",
    synced: "Everything is backed up",
  }[sync.state];

  return (
    <div className={`flex items-center gap-4 rounded-2xl bg-gradient-to-br to-white px-4 py-3 ring-1 ${tone}`}>
      <div className="relative">
        <ServiceTile id={target} size={38} />
        <span
          className={`absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full ring-2 ring-white ${
            !online ? "bg-slate-400" : sync.state === "synced" ? "bg-emerald-500" : sync.state === "syncing" ? "animate-pulse bg-brand-500" : "bg-amber-400"
          }`}
        />
      </div>
      <div className="min-w-0">
        <p className="text-sm font-semibold text-slate-900">{headline}</p>
        <p className="text-xs text-slate-500">
          {sync.lastBackupAt ? `Last full backup ${relativeTime(sync.lastBackupAt)}` : "A backup is a full, unfiltered ledger export"}
          {` · ${DEST_BY_ID[target].name}`}
        </p>
      </div>
      <button onClick={onBackUp} disabled={busy} className="btn-secondary ml-2 shrink-0 px-3 py-1.5 text-xs">
        {busy ? <Spinner className="h-3.5 w-3.5" /> : "Back up now"}
      </button>
    </div>
  );
}
