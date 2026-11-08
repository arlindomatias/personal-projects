"use client";

import { useMemo, useState } from "react";
import { useCloud } from "@/context/CloudContext";
import { useExpenses } from "@/context/ExpenseContext";
import { useToast } from "@/context/ToastContext";
import { DESTINATIONS, DEST_BY_ID } from "@/lib/cloud/destinations";
import { FORMAT_META, toMarkdown, toTSV } from "@/lib/cloud/render";
import { PERIODS, TEMPLATES, TEMPLATE_BY_ID, buildReport, periodRange } from "@/lib/cloud/templates";
import type { DestinationId, FormatId, PeriodId, TemplateId } from "@/lib/cloud/types";
import ConnectDialog from "./ConnectDialog";
import EmailDialog from "./EmailDialog";
import ReportView from "./ReportView";
import ScheduleDialog from "./ScheduleDialog";
import ShareDialog from "./ShareDialog";
import SheetsDialog from "./SheetsDialog";
import { DemoBadge, LiveBadge, ServiceTile, Spinner, copyText } from "./primitives";

type Flow = null | "share" | "email" | "sheets" | "schedule" | { connect: DestinationId; then: () => void };

export default function ExportComposer() {
  const { expenses } = useExpenses();
  const { run, connection } = useCloud();
  const { toast } = useToast();
  const [template, setTemplate] = useState<TemplateId>("monthly");
  const [period, setPeriod] = useState<PeriodId>(TEMPLATE_BY_ID.monthly.defaultPeriod);
  const [destination, setDestination] = useState<DestinationId>("download");
  const [format, setFormat] = useState<FormatId>("csv");
  const [flow, setFlow] = useState<Flow>(null);
  const [running, setRunning] = useState(false);

  const report = useMemo(() => buildReport(expenses, template, period), [expenses, template, period]);
  const periodLabel = periodRange(period).label;
  const dest = DEST_BY_ID[destination];
  const effectiveFormat = dest.formats.includes(format) ? format : dest.formats[0];

  const chooseTemplate = (id: TemplateId) => {
    setTemplate(id);
    setPeriod(TEMPLATE_BY_ID[id].defaultPeriod);
  };

  const runNow = async () => {
    setRunning(true);
    const res = await run({ template, period, format: effectiveFormat, destination, trigger: "manual" });
    setRunning(false);
    if (res) toast(res.job.detail ?? "Export complete");
  };

  const go = () => {
    if (destination === "link") return setFlow("share");
    if (destination === "email") return setFlow("email");
    const proceed = destination === "sheets" ? () => setFlow("sheets") : () => void runNow();
    if (dest.oauth && !connection(destination)) return setFlow({ connect: destination, then: proceed });
    proceed();
  };

  const quickCopy = async (kind: "md" | "tsv") => {
    const ok = await copyText(kind === "md" ? toMarkdown(report) : toTSV(report));
    toast(ok ? (kind === "md" ? "Markdown copied: paste into Notion, Slack or GitHub" : "Grid copied: paste into Sheets, Excel or Airtable") : "Clipboard unavailable", {
      kind: ok ? "success" : "error",
    });
  };

  const actionLabel =
    destination === "download" ? `Download ${FORMAT_META[effectiveFormat].label}` : destination === "link" ? "Create share link" : destination === "email" ? "Compose email" : `Send to ${dest.name}`;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <div className="space-y-6">
        <Step n={1} title="Pick a template">
          <div className="grid gap-2 sm:grid-cols-2">
            {TEMPLATES.map((t) => (
              <button
                key={t.id}
                onClick={() => chooseTemplate(t.id)}
                aria-pressed={template === t.id}
                className={`group rounded-xl border p-3 text-left transition ${
                  template === t.id ? "border-brand-500 bg-brand-50/70 ring-1 ring-brand-500" : "border-slate-200 bg-white hover:border-slate-300 hover:shadow-sm"
                }`}
              >
                <span className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <span aria-hidden className="text-lg">
                    {t.icon}
                  </span>
                  {t.name}
                </span>
                <span className="mt-1 block text-xs text-slate-600">{t.tagline}</span>
                <span className="mt-1.5 block text-[11px] text-slate-400">{t.audience}</span>
              </button>
            ))}
          </div>
        </Step>

        <Step n={2} title="Choose a period">
          <div className="flex flex-wrap gap-1.5">
            {PERIODS.map((p) => (
              <button
                key={p.id}
                onClick={() => setPeriod(p.id)}
                aria-pressed={period === p.id}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  period === p.id ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </Step>

        <Step n={3} title="Send it somewhere">
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-3 xl:grid-cols-5">
            {DESTINATIONS.map((d) => {
              const connected = !d.oauth || !!connection(d.id);
              return (
                <button
                  key={d.id}
                  onClick={() => setDestination(d.id)}
                  aria-pressed={destination === d.id}
                  title={d.blurb}
                  className={`relative flex flex-col items-center gap-1.5 rounded-xl border px-1 py-3 text-center transition ${
                    destination === d.id ? "border-brand-500 bg-white ring-1 ring-brand-500" : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <ServiceTile id={d.id} size={34} />
                  <span className="text-[11px] font-medium leading-tight text-slate-700">{d.name}</span>
                  {d.oauth && (
                    <span
                      className={`absolute right-1.5 top-1.5 h-2 w-2 rounded-full ${connected ? "bg-emerald-500" : "bg-slate-300"}`}
                      aria-label={connected ? "Connected" : "Not connected"}
                    />
                  )}
                </button>
              );
            })}
          </div>
          <p className="mt-2 flex items-center gap-2 text-xs text-slate-500">
            {dest.simulated ? <DemoBadge /> : <LiveBadge />}
            {dest.blurb}
            {dest.oauth && (connection(destination) ? ` Connected as ${connection(destination)!.account}.` : " You'll be asked to connect first.")}
          </p>
        </Step>

        {dest.formats.length > 1 && (
          <Step n={4} title="Format">
            <div className="flex flex-wrap gap-2">
              {dest.formats.map((f) => (
                <button
                  key={f}
                  onClick={() => setFormat(f)}
                  aria-pressed={effectiveFormat === f}
                  className={`rounded-lg border px-3 py-1.5 text-left transition ${
                    effectiveFormat === f ? "border-brand-500 bg-brand-50 text-brand-800" : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <span className="block text-xs font-semibold">{FORMAT_META[f].label}</span>
                  <span className="block text-[10px] text-slate-500">{FORMAT_META[f].hint}</span>
                </button>
              ))}
            </div>
          </Step>
        )}

        <div className="flex flex-col gap-2 sm:flex-row">
          <button onClick={go} disabled={running || report.recordCount === 0} className="btn-primary flex-1 py-2.5">
            {running ? (
              <>
                <Spinner /> Working in the background…
              </>
            ) : (
              <>
                <ServiceTile id={destination} size={20} /> {actionLabel}
              </>
            )}
          </button>
          <button onClick={() => setFlow("schedule")} className="btn-secondary" title="Run this export on a schedule">
            ⏱ Automate this
          </button>
        </div>
        {report.recordCount === 0 && <p className="-mt-3 text-xs text-amber-700">No expenses in {periodLabel.toLowerCase()}. Pick another period.</p>}
      </div>

      {/* Live preview */}
      <aside className="lg:sticky lg:top-24 lg:self-start">
        <div className="card overflow-hidden">
          <div className="flex items-start justify-between gap-3 border-b border-slate-100 bg-gradient-to-br from-slate-50 to-white px-5 py-4">
            <div className="min-w-0">
              <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-brand-600">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand-500" aria-hidden /> Live preview
              </p>
              <h3 className="mt-0.5 truncate text-lg font-semibold text-slate-900">{report.title}</h3>
              <p className="text-xs text-slate-500">
                {report.subtitle} · {report.recordCount.toLocaleString("en-US")} expense{report.recordCount === 1 ? "" : "s"}
              </p>
            </div>
            <div className="flex shrink-0 gap-1">
              <button onClick={() => quickCopy("md")} className="btn-secondary px-2.5 py-1.5 text-xs" title="Copy as Markdown for Notion / Slack">
                Copy MD
              </button>
              <button onClick={() => quickCopy("tsv")} className="btn-secondary px-2.5 py-1.5 text-xs" title="Copy as a grid for spreadsheets">
                Copy grid
              </button>
            </div>
          </div>
          <div className="max-h-[34rem] overflow-y-auto bg-slate-50/40 p-5">
            <ReportView report={report} dense />
          </div>
        </div>
      </aside>

      {flow === "share" && <ShareDialog template={template} period={period} periodLabel={periodLabel} onClose={() => setFlow(null)} />}
      {flow === "email" && <EmailDialog template={template} period={period} periodLabel={periodLabel} onClose={() => setFlow(null)} />}
      {flow === "sheets" && <SheetsDialog template={template} period={period} periodLabel={periodLabel} onClose={() => setFlow(null)} />}
      {flow === "schedule" && (
        <ScheduleDialog
          initial={{
            name: `${TEMPLATE_BY_ID[template].name} → ${dest.name}`,
            template,
            period,
            format: effectiveFormat,
            destination: destination === "link" ? "download" : destination,
            frequency: "monthly",
            time: "09:00",
            weekday: 1,
            monthday: 1,
          }}
          onClose={() => setFlow(null)}
        />
      )}
      {flow && typeof flow === "object" && (
        <ConnectDialog
          id={flow.connect}
          onClose={() => setFlow((f) => (f === flow ? null : f))}
          onConnected={() => {
            const next = flow.then;
            setFlow(null);
            // Let the connection state commit before continuing the flow.
            setTimeout(next, 0);
          }}
        />
      )}
    </div>
  );
}

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section>
      <h3 className="mb-2.5 flex items-center gap-2 text-sm font-semibold text-slate-900">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-slate-900 text-[11px] text-white">{n}</span>
        {title}
      </h3>
      {children}
    </section>
  );
}
