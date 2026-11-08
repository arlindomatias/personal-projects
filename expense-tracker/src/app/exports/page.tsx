"use client";

import { useEffect, useState } from "react";
import { useCloud } from "@/context/CloudContext";
import { useExpenses } from "@/context/ExpenseContext";
import { DEST_BY_ID } from "@/lib/cloud/destinations";
import { relativeTime } from "@/lib/cloud/schedule";
import { periodRange } from "@/lib/cloud/templates";
import type { DestinationId } from "@/lib/cloud/types";
import ExportComposer from "@/components/cloud/ExportComposer";
import ShareDialog from "@/components/cloud/ShareDialog";
import { ActivityPanel, AutomationsPanel, IntegrationsPanel, SharedLinksPanel } from "@/components/cloud/Panels";
import { ServiceTile, Spinner } from "@/components/cloud/primitives";
import { EmptyState, LoadError, Skeleton } from "@/components/States";

const TABS = [
  { id: "export", label: "Export & share" },
  { id: "automations", label: "Automations" },
  { id: "activity", label: "Activity" },
  { id: "links", label: "Shared links" },
  { id: "integrations", label: "Integrations" },
] as const;
type TabId = (typeof TABS)[number]["id"];

const BACKUP_TARGETS: DestinationId[] = ["dropbox", "drive", "onedrive"];

export default function ExportHubPage() {
  const { status, expenses } = useExpenses();
  const cloud = useCloud();
  const [tab, setTab] = useState<TabId>("export");
  const [sharing, setSharing] = useState(false);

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
  const select = (id: TabId) => {
    setTab(id);
    history.replaceState(null, "", `#${id}`);
  };

  const backupTarget = BACKUP_TARGETS.find((d) => cloud.connection(d));
  const backingUp = cloud.activeJobs.some((j) => j.status === "running" && BACKUP_TARGETS.includes(j.request.destination));
  const backUpNow = () => {
    if (!backupTarget) return select("integrations");
    void cloud.run({ template: "ledger", period: "all", format: "json", destination: backupTarget, trigger: "manual" });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">Export Hub</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">Share & export</h1>
          <p className="mt-1 text-sm text-slate-500">Send reports anywhere, share live snapshots, and put backups on autopilot.</p>
        </div>
        {cloud.ready && <SyncCard onBackUp={backUpNow} busy={backingUp} target={backupTarget} />}
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900">
        <span aria-hidden>🧪</span>
        <p>
          <b>Preview build.</b> Third-party integrations (Google, Dropbox, OneDrive, Notion, Slack, email delivery) are simulated and marked
          <span className="mx-1 rounded bg-amber-100 px-1 font-semibold">DEMO</span>. Downloads, share links, QR codes, clipboard export, print-to-PDF,
          fingerprints and scheduling all work for real.
        </p>
      </div>

      <div role="tablist" aria-label="Export hub sections" className="flex gap-1 overflow-x-auto border-b border-slate-200">
        {TABS.map((t) => {
          const count =
            t.id === "automations" ? cloud.schedules.filter((s) => s.active).length : t.id === "links" ? cloud.shares.length : t.id === "integrations" ? cloud.connections.length : 0;
          return (
            <button
              key={t.id}
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => select(t.id)}
              className={`-mb-px flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition ${
                tab === t.id ? "border-brand-500 text-slate-900" : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              {t.label}
              {count > 0 && <span className="rounded-full bg-slate-100 px-1.5 text-[11px] tabular-nums text-slate-600">{count}</span>}
              {t.id === "activity" && cloud.activeJobs.some((j) => j.status === "running") && <Spinner className="h-3 w-3 text-brand-500" />}
            </button>
          );
        })}
      </div>

      <div role="tabpanel">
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

      {sharing && <ShareDialog template="monthly" period="this-year" periodLabel={periodRange("this-year").label} onClose={() => setSharing(false)} />}
    </div>
  );
}

function SyncCard({ onBackUp, busy, target }: { onBackUp: () => void; busy: boolean; target?: DestinationId }) {
  const { sync, online } = useCloud();
  const tone =
    sync.state === "synced" ? "from-emerald-50 ring-emerald-200" : sync.state === "syncing" ? "from-brand-50 ring-brand-100" : "from-amber-50 ring-amber-200";
  const headline = {
    syncing: "Syncing in the background…",
    offline: "You're offline: exports will resume when you reconnect",
    never: "No cloud backup yet",
    pending: `${sync.pendingChanges} change${sync.pendingChanges === 1 ? "" : "s"} not backed up`,
    synced: "Everything is backed up",
  }[sync.state];

  return (
    <div className={`flex items-center gap-4 rounded-2xl bg-gradient-to-br to-white px-4 py-3 ring-1 ${tone}`}>
      <div className="relative">
        {target ? <ServiceTile id={target} size={38} /> : <span className="flex h-[38px] w-[38px] items-center justify-center rounded-xl bg-slate-200 text-lg">☁️</span>}
        <span
          className={`absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full ring-2 ring-white ${
            !online ? "bg-slate-400" : sync.state === "synced" ? "bg-emerald-500" : sync.state === "syncing" ? "animate-pulse bg-brand-500" : "bg-amber-400"
          }`}
        />
      </div>
      <div className="min-w-0">
        <p className="text-sm font-semibold text-slate-900">{headline}</p>
        <p className="text-xs text-slate-500">
          {sync.lastBackupAt ? `Last backup ${relativeTime(sync.lastBackupAt)}` : "Connect a cloud drive to protect your data"}
          {target && ` · ${DEST_BY_ID[target].name}`}
        </p>
      </div>
      <button onClick={onBackUp} disabled={busy} className="btn-secondary ml-2 shrink-0 px-3 py-1.5 text-xs">
        {busy ? <Spinner className="h-3.5 w-3.5" /> : target ? "Back up now" : "Connect"}
      </button>
    </div>
  );
}
