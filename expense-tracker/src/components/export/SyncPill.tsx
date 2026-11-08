"use client";

import Link from "next/link";
import { useExport } from "@/context/ExportContext";
import { relativeTime } from "@/lib/export/schedule";
import { Spinner } from "./primitives";

/** Compact sync indicator for the navbar; links into the Export Hub. */
export default function SyncPill() {
  const { ready, sync } = useExport();
  if (!ready) return null;
  const { state, lastBackupAt, pendingChanges } = sync;

  const view = {
    syncing: { dot: <Spinner className="h-3.5 w-3.5 text-brand-500" />, text: "Syncing…", tone: "text-brand-700 bg-brand-50 ring-brand-100" },
    offline: { dot: <Dot c="bg-slate-400" />, text: "Offline", tone: "text-slate-600 bg-slate-100 ring-slate-200" },
    never: { dot: <Dot c="bg-amber-400" />, text: "Not backed up", tone: "text-amber-800 bg-amber-50 ring-amber-200" },
    pending: {
      dot: <Dot c="bg-amber-400" />,
      text: pendingChanges ? `${pendingChanges} change${pendingChanges === 1 ? "" : "s"} to back up` : "Changes to back up",
      tone: "text-amber-800 bg-amber-50 ring-amber-200",
    },
    synced: { dot: <Dot c="bg-emerald-500" />, text: "Backed up", tone: "text-emerald-800 bg-emerald-50 ring-emerald-200" },
  }[state];

  return (
    <Link
      href="/exports#activity"
      title={lastBackupAt ? `Last full backup ${relativeTime(lastBackupAt)}` : "No full backup yet. Make one in Share & Export."}
      className={`hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 transition hover:brightness-95 md:inline-flex ${view.tone}`}
    >
      {view.dot}
      {view.text}
    </Link>
  );
}

const Dot = ({ c }: { c: string }) => <span className={`h-2 w-2 rounded-full ${c}`} aria-hidden />;
