"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import ReportView from "@/components/export/ReportView";
import { Spinner } from "@/components/export/primitives";
import { fileName, render, triggerDownload } from "@/lib/export/render";
import { relativeTime } from "@/lib/export/schedule";
import { decodeShare, type SharePayload } from "@/lib/export/share";

type State = { kind: "loading" } | { kind: "invalid" } | { kind: "expired"; payload: SharePayload } | { kind: "ok"; payload: SharePayload };

export default function SharedSnapshotPage() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    const load = async () => {
      const fragment = new URLSearchParams(window.location.hash.slice(1)).get("r");
      if (!fragment) return setState({ kind: "invalid" });
      try {
        const payload = await decodeShare(fragment);
        const expired = payload.expiresAt !== null && new Date(payload.expiresAt) < new Date();
        setState({ kind: expired ? "expired" : "ok", payload });
      } catch {
        setState({ kind: "invalid" });
      }
    };
    void load();
    window.addEventListener("hashchange", load);
    return () => window.removeEventListener("hashchange", load);
  }, []);

  if (state.kind === "loading")
    return (
      <div className="flex justify-center py-24 text-slate-400" role="status" aria-label="Opening snapshot">
        <Spinner className="h-6 w-6" />
      </div>
    );

  if (state.kind !== "ok")
    return (
      <div className="mx-auto max-w-md py-20 text-center">
        <p className="text-4xl" aria-hidden>
          {state.kind === "expired" ? "⌛" : "🔗"}
        </p>
        <h1 className="mt-4 text-xl font-semibold text-slate-900">{state.kind === "expired" ? "This link has expired" : "This link can't be opened"}</h1>
        <p className="mt-2 text-sm text-slate-500">
          {state.kind === "expired"
            ? `It expired ${relativeTime(state.payload.expiresAt!)}. Ask the sender for a new one.`
            : "It may have been cut off when it was copied. Make sure you have the complete link."}
        </p>
        <Link href="/" className="btn-secondary mt-6">
          Go to Spendwise
        </Link>
      </div>
    );

  const { report, createdAt, expiresAt } = state.payload;
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-slate-900 px-4 py-3 text-sm text-slate-200 print:hidden">
        <span aria-hidden>🔒</span>
        <p className="flex-1">
          Read-only snapshot shared {relativeTime(createdAt)}
          {expiresAt ? ` · available until ${new Date(expiresAt).toLocaleDateString("en-US", { dateStyle: "medium" })}` : ""}
          {report.redacted ? " · descriptions hidden by the sender" : ""}
        </p>
        <button onClick={() => triggerDownload(render(report, "csv"), fileName(report, "csv"))} className="rounded-lg bg-white/10 px-3 py-1.5 text-xs font-medium hover:bg-white/20">
          Download CSV
        </button>
        <button onClick={() => window.print()} className="rounded-lg bg-white/10 px-3 py-1.5 text-xs font-medium hover:bg-white/20">
          Print
        </button>
        <button onClick={() => triggerDownload(render(report, "pdf"), fileName(report, "pdf"))} className="rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-slate-900 hover:bg-slate-100">
          Download PDF
        </button>
      </div>

      <header>
        <h1 className="text-3xl font-semibold tracking-tight text-slate-900">{report.title}</h1>
        <p className="mt-1 text-slate-500">
          {report.subtitle}
          {report.scopeNote && ` · ${report.scopeNote}`}
        </p>
      </header>

      <ReportView report={report} maxRows={25} />

      <p className="border-t border-slate-200 pt-4 text-center text-xs text-slate-400">
        Shared with Spendwise. This page was rebuilt from the link itself; no data was loaded from a server.
        <br />
        <Link href="/" className="text-brand-600 hover:underline">
          Track your own spending with Spendwise
        </Link>
      </p>
    </div>
  );
}
