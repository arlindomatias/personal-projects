"use client";

import { useMemo, useState } from "react";
import Modal from "@/components/Modal";
import { newExportId, useExport } from "@/context/ExportContext";
import { useExpenses } from "@/context/ExpenseContext";
import { useToast } from "@/context/ToastContext";
import { toTSV } from "@/lib/export/render";
import { TEMPLATE_BY_ID, buildReport } from "@/lib/export/templates";
import type { ExportScope, Schedule, TemplateId } from "@/lib/export/types";
import { DemoBadge, LiveBadge, ServiceTile, Spinner, Toggle, copyText } from "./primitives";

const EXISTING = ["Household Budget 2026", "Spendwise Expenses", "Taxes - shared with accountant"];
const COLS = "ABCDEFGH";

interface Props {
  template: TemplateId;
  scope: ExportScope;
  periodLabel: string;
  onClose: () => void;
}

export default function SheetsDialog({ template, scope, periodLabel, onClose }: Props) {
  const { run, connection, saveSchedule, schedules } = useExport();
  const { expenses } = useExpenses();
  const { toast } = useToast();
  const conn = connection("sheets");
  const t = TEMPLATE_BY_ID[template];
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [newName, setNewName] = useState(`Spendwise · ${t.name}`);
  const [existing, setExisting] = useState(EXISTING[1]);
  const [tab, setTab] = useState(periodLabel);
  const [keepSynced, setKeepSynced] = useState(true);
  const [phase, setPhase] = useState<"setup" | "writing" | "done">("setup");

  const report = useMemo(() => buildReport(expenses, template, scope), [expenses, template, scope]);
  const main = report.tables[report.tables.length - 1];
  const sheet = mode === "new" ? newName.trim() || "Untitled spreadsheet" : existing;

  const target = `${sheet} › ${tab}`;
  // A custom date range can't be refreshed meaningfully, so syncing needs a relative period.
  const canSync = scope.period !== "custom";

  const write = async () => {
    setPhase("writing");
    const res = await run({ ...scope, template, format: "csv", destination: "sheets", target, trigger: "manual" });
    if (res && keepSynced && canSync) {
      // Upsert: writing to the same sheet tab again updates its sync instead of adding a duplicate.
      const existing = schedules.find((s) => s.destination === "sheets" && s.target === target);
      const now = new Date().toISOString();
      saveSchedule({
        ...(existing ?? { id: newExportId(), createdAt: now, frequency: "daily", time: "06:00", weekday: 1, monthday: 1, active: true }),
        name: `Sync “${sheet}”`,
        template,
        period: scope.period as Schedule["period"],
        categories: scope.categories,
        format: "csv",
        destination: "sheets",
        target,
        lastRunAt: now,
        lastStatus: "succeeded",
      });
    }
    setPhase(res ? "done" : "setup");
  };

  const copyGrid = async () => {
    if (await copyText(toTSV(report))) toast("Copied! Paste into any Google Sheet with Ctrl/Cmd+V.");
    else toast("Clipboard unavailable in this browser.", { kind: "error" });
  };

  if (phase === "done")
    return (
      <Modal title="Spreadsheet updated" onClose={onClose} size="sm">
        <div className="text-center">
          <ServiceTile id="sheets" size={52} />
          <p className="mt-4 text-sm text-slate-600">
            Wrote <b>{main.rows.length}</b> rows to <b>{sheet}</b> › {tab}.
          </p>
          {keepSynced && canSync && <p className="mt-1 text-xs text-slate-500">It will refresh every morning at 6:00 AM. Manage it in Automations.</p>}
          <p className="mt-3 flex items-center justify-center gap-2 text-xs text-slate-500">
            <DemoBadge /> The Google Sheets write is simulated.
          </p>
          <button onClick={onClose} className="btn-primary mt-6 w-full" autoFocus>
            Done
          </button>
        </div>
      </Modal>
    );

  return (
    <Modal title="Send to Google Sheets" description={`${t.name} · ${periodLabel}${conn ? ` · ${conn.account}` : ""}`} onClose={phase === "writing" ? () => {} : onClose} size="lg">
      <fieldset disabled={phase === "writing"} className="grid gap-5 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div className="space-y-4">
          <div role="radiogroup" aria-label="Spreadsheet" className="space-y-2">
            {(["new", "existing"] as const).map((m) => (
              <label
                key={m}
                className={`block cursor-pointer rounded-xl border p-3 transition ${mode === m ? "border-[#188038] bg-[#e6f4ea]" : "border-slate-200 hover:bg-slate-50"}`}
              >
                <span className="flex items-center gap-2 text-sm font-medium text-slate-800">
                  <input type="radio" checked={mode === m} onChange={() => setMode(m)} className="accent-[#188038]" />
                  {m === "new" ? "Create a new spreadsheet" : "Add to an existing one"}
                </span>
                {mode === m &&
                  (m === "new" ? (
                    <input value={newName} onChange={(e) => setNewName(e.target.value)} className="input mt-2" aria-label="Spreadsheet name" />
                  ) : (
                    <select value={existing} onChange={(e) => setExisting(e.target.value)} className="input mt-2" aria-label="Existing spreadsheet">
                      {EXISTING.map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  ))}
              </label>
            ))}
          </div>
          <label className="block text-xs font-medium text-slate-600">
            Tab name
            <input value={tab} onChange={(e) => setTab(e.target.value)} className="input mt-1" />
          </label>
          <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
            <div>
              <p className="text-sm font-medium text-slate-800">Keep in sync</p>
              <p className="text-xs text-slate-500">{canSync ? "Rewrite this tab every morning" : "Not available for a custom date range"}</p>
            </div>
            <Toggle checked={keepSynced && canSync} onChange={(v) => canSync && setKeepSynced(v)} label="Keep in sync" />
          </div>
        </div>

        {/* Spreadsheet-looking preview */}
        <div className="min-w-0">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Preview · {main.heading}</p>
          <div className="overflow-hidden rounded-lg border border-slate-300 bg-white font-mono text-[11px]">
            <div className="overflow-x-auto">
              <table className="w-full border-collapse">
                <thead>
                  <tr className="bg-slate-100 text-slate-500">
                    <th className="w-8 border-b border-r border-slate-300" />
                    {main.columns.map((_, i) => (
                      <th key={i} className="border-b border-r border-slate-300 px-2 py-0.5 font-normal">
                        {COLS[i]}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[main.columns, ...main.rows.slice(0, 7)].map((r, ri) => (
                    <tr key={ri} className={ri === 0 ? "bg-[#e6f4ea] font-semibold text-slate-800" : "text-slate-700"}>
                      <td className="border-b border-r border-slate-300 bg-slate-100 px-1 text-center text-slate-500">{ri + 1}</td>
                      {r.map((v, i) => (
                        <td
                          key={i}
                          className={`max-w-[9rem] truncate border-b border-r border-slate-200 px-2 py-1 ${main.numeric?.includes(i) && ri ? "text-right" : ""}`}
                        >
                          {v}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center gap-1 border-t border-slate-300 bg-slate-50 px-2 py-1 text-slate-600">
              <span className="rounded-t border border-b-0 border-slate-300 bg-white px-2 py-0.5 font-sans font-medium text-[#188038]">{tab || "Sheet1"}</span>
              <span className="ml-auto font-sans text-slate-400">{main.rows.length + 1} rows</span>
            </div>
          </div>
          <button onClick={copyGrid} type="button" className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50">
            <LiveBadge /> Or copy as a grid and paste into any sheet
          </button>
        </div>
      </fieldset>

      <div className="mt-6 flex justify-end gap-2 border-t border-slate-100 pt-4">
        <button onClick={onClose} disabled={phase === "writing"} className="btn-secondary">
          Cancel
        </button>
        <button onClick={write} disabled={phase === "writing" || !tab.trim()} className="btn-primary bg-[#188038] hover:bg-[#146c2e]">
          {phase === "writing" ? (
            <>
              <Spinner /> Writing rows…
            </>
          ) : (
            "Write to sheet"
          )}
        </button>
      </div>
    </Modal>
  );
}
