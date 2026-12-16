"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useExpenses } from "./ExpenseContext";
import { useToast } from "./ToastContext";
import { BACKUP_DESTINATIONS, DEST_BY_ID, defaultTarget } from "@/lib/export/destinations";
import { isDue } from "@/lib/export/schedule";
import { isAllCategories } from "@/lib/export/scope";
import type { Connection, DestinationId, ExportJob, ExportRequest, Report, Schedule, ShareRecord } from "@/lib/export/types";

/**
 * Report building, rendering (incl. the PDF writer) and share encoding are
 * loaded on first use, so the provider that sits on every page stays small.
 */
const loadEngine = () =>
  Promise.all([import("@/lib/export/render"), import("@/lib/export/share"), import("@/lib/export/templates")]).then(([render, share, templates]) => ({
    ...render,
    ...share,
    ...templates,
  }));

/* ------------------------------------------------------------------ persistence */

const KEYS = {
  connections: "spendwise:export:connections",
  history: "spendwise:export:history",
  schedules: "spendwise:export:schedules",
  shares: "spendwise:export:shares",
};
const HISTORY_LIMIT = 100;
const SHARES_LIMIT = 30;

function readList<T>(key: string, isItem: (x: unknown) => boolean): T[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(key) ?? "[]");
    return Array.isArray(parsed) ? (parsed.filter(isItem) as T[]) : [];
  } catch {
    return [];
  }
}

const hasId = (x: unknown) => !!x && typeof x === "object" && typeof (x as { id?: unknown }).id === "string";
const isJob = (x: unknown) => hasId(x) && typeof (x as ExportJob).request?.template === "string" && typeof (x as ExportJob).status === "string";

/**
 * localStorage-backed list that loads after mount (keeps SSR markup stable),
 * validates what it reads, and reports, rather than throws, when storage is full.
 */
function useStoredList<T>(key: string, isItem: (x: unknown) => boolean, onWriteError: () => void) {
  const [value, setValue] = useState<T[]>([]);
  const [ready, setReady] = useState(false);
  const onError = useRef(onWriteError);
  onError.current = onWriteError;
  useEffect(() => {
    setValue(readList<T>(key, isItem));
    setReady(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => {
    if (!ready) return;
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      onError.current();
    }
  }, [key, value, ready]);
  return [value, setValue, ready] as const;
}

/* ------------------------------------------------------------------ api */

export type SyncState = "syncing" | "offline" | "never" | "pending" | "synced";

export interface RunResult {
  job: ExportJob;
  url?: string;
}

interface ExportApi {
  ready: boolean;
  online: boolean;
  connections: Connection[];
  connection: (id: DestinationId) => Connection | undefined;
  connect: (id: DestinationId, account: string, folder?: string) => void;
  disconnect: (id: DestinationId) => void;
  /** Active jobs first, then history (newest first). */
  jobs: ExportJob[];
  /** Jobs running now or finished within the last few seconds (for the activity tray). */
  activeJobs: ExportJob[];
  run: (req: ExportRequest) => Promise<RunResult | null>;
  clearHistory: () => void;
  schedules: Schedule[];
  saveSchedule: (s: Schedule) => void;
  removeSchedule: (id: string) => void;
  shares: ShareRecord[];
  forgetShare: (id: string) => void;
  sync: { state: SyncState; lastBackupAt: string | null; pendingChanges: number; hasUnsavedDeletions: boolean };
}

const ExportCtx = createContext<ExportApi | null>(null);

export const newExportId = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const untilOnline = () =>
  navigator.onLine ? Promise.resolve() : new Promise<void>((r) => window.addEventListener("online", () => r(), { once: true }));

/** A successful export that captured everything: the full, unfiltered, unredacted ledger. */
export const isBackup = (j: ExportJob) =>
  j.status === "succeeded" &&
  j.request.template === "ledger" &&
  j.request.period === "all" &&
  isAllCategories(j.request.categories) &&
  !j.request.redact &&
  BACKUP_DESTINATIONS.includes(j.request.destination);

export function ExportProvider({ children }: { children: ReactNode }) {
  const { expenses, status, lastChangeAt } = useExpenses();
  const { toast } = useToast();
  const warned = useRef(false);
  const storageFull = useCallback(() => {
    if (warned.current) return;
    warned.current = true;
    toast("Browser storage is full, so export history couldn't be saved. Clear some history to free space.", { kind: "error", duration: 8000 });
  }, [toast]);

  const [connections, setConnections, connReady] = useStoredList<Connection>(KEYS.connections, hasId, storageFull);
  const [history, setHistory, histReady] = useStoredList<ExportJob>(KEYS.history, isJob, storageFull);
  const [schedules, setSchedules, schedReady] = useStoredList<Schedule>(KEYS.schedules, hasId, storageFull);
  const [shares, setShares, sharesReady] = useStoredList<ShareRecord>(KEYS.shares, hasId, storageFull);
  const [active, setActive] = useState<ExportJob[]>([]);
  const [online, setOnline] = useState(true);
  const ready = connReady && histReady && schedReady && sharesReady;

  // Refs let long-running jobs read the latest data without re-creating `run`.
  const expensesRef = useRef(expenses);
  expensesRef.current = expenses;
  const connRef = useRef(connections);
  connRef.current = connections;

  useEffect(() => {
    setOnline(navigator.onLine);
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  const connect = useCallback(
    (id: DestinationId, account: string, folder?: string) => {
      const next = [...connRef.current.filter((c) => c.id !== id), { id, account, folder, connectedAt: new Date().toISOString() }];
      connRef.current = next; // visible to a job started before the next render
      setConnections(next);
    },
    [setConnections],
  );
  const disconnect = useCallback((id: DestinationId) => setConnections((cs) => cs.filter((c) => c.id !== id)), [setConnections]);
  const connection = useCallback((id: DestinationId) => connections.find((c) => c.id === id), [connections]);

  const run = useCallback<ExportApi["run"]>(
    async (req) => {
      const dest = DEST_BY_ID[req.destination];
      const conn = connRef.current.find((c) => c.id === dest.id);
      const target = req.target || defaultTarget(dest.id, conn?.folder);
      const format = dest.formats.includes(req.format) ? req.format : dest.formats[0];
      const request: ExportRequest = { ...req, format, target };
      const id = newExportId();
      const job: ExportJob = { id, request, status: "queued", stage: "Queued", progress: 0, createdAt: new Date().toISOString() };
      setActive((a) => [job, ...a]);
      const patch = (p: Partial<ExportJob>) => setActive((a) => a.map((j) => (j.id === id ? { ...j, ...p } : j)));

      try {
        if (dest.oauth && !conn) throw new Error(`${dest.name} isn't connected. Reconnect it in Integrations.`);
        const { FORMAT_META, fileName, render, sha256, triggerDownload, EXPIRY_OPTIONS, encodeShare, shareUrl, buildReport } = await loadEngine();
        const steps = ["Collecting records", `Rendering ${FORMAT_META[format].label}`, ...dest.deliverySteps(target)];
        let report = null as Report | null;
        let blob: Blob | null = null;
        let filename = "";
        let fingerprint: string | undefined;

        for (let i = 0; i < steps.length; i++) {
          patch({ status: "running", stage: steps[i], progress: i / steps.length });
          if (dest.simulated) {
            if (i >= 2 && !navigator.onLine) {
              patch({ stage: "Waiting for connection - will resume automatically" });
              await untilOnline();
              patch({ stage: steps[i] });
            }
            // Mock network latency only for mock services; real work is never slowed down.
            await wait(450 + Math.random() * 450);
          } else {
            await wait(0); // yield so progress can paint
          }
          if (i === 0) report = buildReport(expensesRef.current, req.template, req);
          if (i === 1) {
            blob = render(report!, format);
            filename = fileName(report!, format, req.filename);
            fingerprint = await sha256(blob);
          }
        }

        let url: string | undefined;
        if (dest.id === "download" || (dest.id === "email" && req.attach)) triggerDownload(blob!, filename);
        if (dest.id === "link") {
          const ms = EXPIRY_OPTIONS.find((o) => o.id === req.expiry)?.ms ?? null;
          const now = new Date();
          const expiresAt = ms ? new Date(now.getTime() + ms).toISOString() : null;
          url = shareUrl(window.location.origin, await encodeShare({ v: 1, report: report!, createdAt: now.toISOString(), expiresAt }));
          const record: ShareRecord = {
            id,
            title: `${report!.title} · ${report!.subtitle}${report!.scopeNote ? ` · ${report!.scopeNote}` : ""}`,
            template: req.template,
            url,
            createdAt: now.toISOString(),
            expiresAt,
            redacted: !!report!.redacted,
          };
          setShares((s) => [record, ...s].slice(0, SHARES_LIMIT));
        }

        const done: ExportJob = {
          ...job,
          status: "succeeded",
          stage: "Done",
          progress: 1,
          finishedAt: new Date().toISOString(),
          filename: dest.id === "link" || (dest.id === "email" && !req.attach) ? undefined : filename,
          bytes: url ? url.length : blob!.size,
          records: report!.recordCount,
          fingerprint,
          detail: dest.doneDetail(dest.id === "email" && !req.attach ? "" : filename, target, conn?.account),
        };
        patch(done);
        setHistory((h) => [done, ...h].slice(0, HISTORY_LIMIT));
        if (req.scheduleId) setSchedules((ss) => ss.map((s) => (s.id === req.scheduleId ? { ...s, lastStatus: "succeeded" } : s)));
        return { job: done, url };
      } catch (err) {
        const failed: ExportJob = {
          ...job,
          status: "failed",
          stage: "Failed",
          progress: 1,
          finishedAt: new Date().toISOString(),
          error: err instanceof Error ? err.message : "Export failed",
        };
        patch(failed);
        setHistory((h) => [failed, ...h].slice(0, HISTORY_LIMIT));
        if (req.scheduleId) setSchedules((ss) => ss.map((s) => (s.id === req.scheduleId ? { ...s, lastStatus: "failed" } : s)));
        toast(failed.error!, { kind: "error" });
        return null;
      } finally {
        // Keep finished jobs visible in the tray for a few seconds, then retire them.
        setTimeout(() => setActive((a) => a.filter((j) => j.id !== id)), 6000);
      }
    },
    [setHistory, setSchedules, setShares, toast],
  );

  /* -------------------------------------------- automations: run due schedules (and catch up missed ones) */
  const schedulesRef = useRef(schedules);
  schedulesRef.current = schedules;
  const fired = useRef(new Set<string>()); // guards against double-firing before state settles
  useEffect(() => {
    if (!ready || status !== "ready") return;
    const tick = () => {
      const now = new Date();
      for (const s of schedulesRef.current.filter((x) => isDue(x, now))) {
        const key = `${s.id}:${s.lastRunAt ?? s.createdAt}`;
        if (fired.current.has(key)) continue;
        fired.current.add(key);
        setSchedules((ss) => ss.map((x) => (x.id === s.id ? { ...x, lastRunAt: now.toISOString(), lastStatus: "running" } : x)));
        toast(`Automation “${s.name}” is running`, { kind: "info" });
        void run({
          template: s.template,
          period: s.period,
          categories: s.categories,
          format: s.format,
          destination: s.destination,
          target: s.target,
          trigger: "schedule",
          scheduleId: s.id,
        });
      }
    };
    tick();
    const t = setInterval(tick, 30_000);
    return () => clearInterval(t);
  }, [ready, status, run, setSchedules, toast]);

  /* -------------------------------------------- sync indicator */
  const sync = useMemo(() => {
    const lastBackupAt = history.find(isBackup)?.finishedAt ?? null;
    const pendingChanges = lastBackupAt ? expenses.filter((e) => e.updatedAt > lastBackupAt).length : expenses.length;
    // Deletions leave nothing behind in `expenses`, so compare against the last-change timestamp too.
    const hasUnsavedDeletions = !!lastBackupAt && !!lastChangeAt && lastChangeAt > lastBackupAt && pendingChanges === 0;
    const state: SyncState = active.some((j) => j.status === "running" || j.status === "queued")
      ? "syncing"
      : !online
        ? "offline"
        : !lastBackupAt
          ? "never"
          : pendingChanges || hasUnsavedDeletions
            ? "pending"
            : "synced";
    return { state, lastBackupAt, pendingChanges, hasUnsavedDeletions };
  }, [history, expenses, lastChangeAt, active, online]);

  const jobs = useMemo(() => {
    const seen = new Set(active.map((j) => j.id));
    return [...active, ...history.filter((j) => !seen.has(j.id))];
  }, [active, history]);

  const api: ExportApi = {
    ready,
    online,
    connections,
    connection,
    connect,
    disconnect,
    jobs,
    activeJobs: active,
    run,
    clearHistory: () => setHistory([]),
    schedules,
    saveSchedule: (s) => setSchedules((ss) => (ss.some((x) => x.id === s.id) ? ss.map((x) => (x.id === s.id ? s : x)) : [...ss, s])),
    removeSchedule: (id) => setSchedules((ss) => ss.filter((s) => s.id !== id)),
    shares,
    forgetShare: (id) => setShares((s) => s.filter((x) => x.id !== id)),
    sync,
  };

  return <ExportCtx.Provider value={api}>{children}</ExportCtx.Provider>;
}

export function useExport() {
  const ctx = useContext(ExportCtx);
  if (!ctx) throw new Error("useExport must be used inside ExportProvider");
  return ctx;
}
