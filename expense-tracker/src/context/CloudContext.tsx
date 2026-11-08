"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useExpenses } from "./ExpenseContext";
import { useToast } from "./ToastContext";
import { DEST_BY_ID, defaultTarget } from "@/lib/cloud/destinations";
import { FORMAT_META, fileName, render, sha256, triggerDownload } from "@/lib/cloud/render";
import { isDue } from "@/lib/cloud/schedule";
import { EXPIRY_OPTIONS, encodeShare, shareUrl } from "@/lib/cloud/share";
import { buildReport } from "@/lib/cloud/templates";
import type { Connection, DestinationId, ExportJob, ExportRequest, Schedule, ShareRecord } from "@/lib/cloud/types";

/* ------------------------------------------------------------------ persistence */

const KEYS = {
  connections: "spendwise:cloud:connections",
  history: "spendwise:cloud:history",
  schedules: "spendwise:cloud:schedules",
  shares: "spendwise:cloud:shares",
};

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

/** localStorage-backed state that loads after mount (keeps SSR markup stable). */
function useStored<T>(key: string, fallback: T) {
  const [value, setValue] = useState<T>(fallback);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setValue(read(key, fallback));
    setReady(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => {
    if (ready) localStorage.setItem(key, JSON.stringify(value));
  }, [key, value, ready]);
  return [value, setValue, ready] as const;
}

/* ------------------------------------------------------------------ api */

export type SyncState = "syncing" | "offline" | "never" | "pending" | "synced";

export interface RunResult {
  job: ExportJob;
  url?: string;
}

interface CloudApi {
  ready: boolean;
  online: boolean;
  connections: Connection[];
  connection: (id: DestinationId) => Connection | undefined;
  connect: (id: DestinationId, account: string, folder?: string) => void;
  disconnect: (id: DestinationId) => void;
  jobs: ExportJob[];
  /** Jobs running now or finished within the last few seconds (for the activity tray). */
  activeJobs: ExportJob[];
  run: (req: ExportRequest & { expiry?: string }) => Promise<RunResult | null>;
  clearHistory: () => void;
  schedules: Schedule[];
  saveSchedule: (s: Schedule) => void;
  removeSchedule: (id: string) => void;
  shares: ShareRecord[];
  forgetShare: (id: string) => void;
  sync: { state: SyncState; lastBackupAt: string | null; pendingChanges: number };
}

const CloudCtx = createContext<CloudApi | null>(null);

const BACKUP_DESTINATIONS: DestinationId[] = ["drive", "dropbox", "onedrive", "sheets"];
const newId = () => crypto.randomUUID?.() ?? `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const untilOnline = () =>
  navigator.onLine ? Promise.resolve() : new Promise<void>((r) => window.addEventListener("online", () => r(), { once: true }));

export function CloudProvider({ children }: { children: ReactNode }) {
  const { expenses, status } = useExpenses();
  const { toast } = useToast();
  const [connections, setConnections, connReady] = useStored<Connection[]>(KEYS.connections, []);
  const [history, setHistory, histReady] = useStored<ExportJob[]>(KEYS.history, []);
  const [schedules, setSchedules, schedReady] = useStored<Schedule[]>(KEYS.schedules, []);
  const [shares, setShares, sharesReady] = useStored<ShareRecord[]>(KEYS.shares, []);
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

  const run = useCallback<CloudApi["run"]>(
    async (req) => {
      const dest = DEST_BY_ID[req.destination];
      const conn = connRef.current.find((c) => c.id === dest.id);
      const target =
        req.destination === "email"
          ? (req.recipients ?? []).length > 1
            ? `${req.recipients![0]} +${req.recipients!.length - 1}`
            : (req.recipients?.[0] ?? "")
          : req.target || defaultTarget(dest.id, conn?.folder);
      const format = dest.formats.includes(req.format) ? req.format : dest.formats[0];
      const request: ExportRequest = { ...req, format, target };
      const id = newId();
      const job: ExportJob = { id, request, status: "queued", stage: "Queued", progress: 0, createdAt: new Date().toISOString() };
      setActive((a) => [job, ...a]);
      const patch = (p: Partial<ExportJob>) => setActive((a) => a.map((j) => (j.id === id ? { ...j, ...p } : j)));

      try {
        if (dest.oauth && !conn) throw new Error(`${dest.name} isn't connected. Reconnect it in Integrations.`);
        const steps = ["Collecting records", `Rendering ${FORMAT_META[format].label}`, ...dest.deliverySteps(target)];
        let report = null as ReturnType<typeof buildReport> | null;
        let blob: Blob | null = null;
        let filename = "";
        let fingerprint = "";

        for (let i = 0; i < steps.length; i++) {
          patch({ status: "running", stage: steps[i], progress: i / steps.length });
          if (i >= 2 && dest.simulated && !navigator.onLine) {
            patch({ stage: "Waiting for connection - will resume automatically" });
            await untilOnline();
            patch({ stage: steps[i] });
          }
          await wait(i === 0 ? 300 : dest.id === "download" ? 350 : 500 + Math.random() * 500);
          if (i === 0) report = buildReport(expensesRef.current, req.template, req.period, { redact: req.redact });
          if (i === 1) {
            blob = render(report!, format);
            filename = fileName(report!, format);
            fingerprint = await sha256(blob);
          }
        }

        let url: string | undefined;
        if (dest.id === "download") triggerDownload(blob!, filename);
        if (dest.id === "link") {
          const ms = EXPIRY_OPTIONS.find((o) => o.id === req.expiry)?.ms ?? null;
          const now = new Date();
          const expiresAt = ms ? new Date(now.getTime() + ms).toISOString() : null;
          url = shareUrl(window.location.origin, await encodeShare({ v: 1, report: report!, createdAt: now.toISOString(), expiresAt }));
          setShares((s) =>
            [{ id, title: `${report!.title} · ${report!.subtitle}`, template: req.template, url: url!, createdAt: now.toISOString(), expiresAt, redacted: !!req.redact }, ...s].slice(0, 50),
          );
        }

        const done: ExportJob = {
          ...job,
          status: "succeeded",
          stage: "Done",
          progress: 1,
          finishedAt: new Date().toISOString(),
          filename,
          bytes: url ? url.length : blob!.size,
          records: report!.recordCount,
          fingerprint,
          detail: dest.doneDetail(filename, target, conn?.account),
        };
        patch(done);
        setHistory((h) => [done, ...h].slice(0, 100));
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
        setHistory((h) => [failed, ...h].slice(0, 100));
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
          format: s.format,
          destination: s.destination,
          recipients: s.recipients,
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
    const lastBackupAt =
      history.find((j) => j.status === "succeeded" && BACKUP_DESTINATIONS.includes(j.request.destination))?.finishedAt ?? null;
    const pendingChanges = lastBackupAt ? expenses.filter((e) => e.updatedAt > lastBackupAt).length : expenses.length;
    const state: SyncState = active.some((j) => j.status === "running" || j.status === "queued")
      ? "syncing"
      : !online
        ? "offline"
        : !lastBackupAt
          ? "never"
          : pendingChanges
            ? "pending"
            : "synced";
    return { state, lastBackupAt, pendingChanges };
  }, [history, expenses, active, online]);

  const jobs = useMemo(() => {
    const seen = new Set(active.map((j) => j.id));
    return [...active, ...history.filter((j) => !seen.has(j.id))];
  }, [active, history]);

  const api: CloudApi = {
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

  return <CloudCtx.Provider value={api}>{children}</CloudCtx.Provider>;
}

export function useCloud() {
  const ctx = useContext(CloudCtx);
  if (!ctx) throw new Error("useCloud must be used inside CloudProvider");
  return ctx;
}

export const newCloudId = newId;
