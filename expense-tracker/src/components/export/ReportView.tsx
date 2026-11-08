"use client";

import { useState } from "react";
import type { Report } from "@/lib/export/types";

export default function ReportView({ report, maxRows = 8, dense }: { report: Report; maxRows?: number; dense?: boolean }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="space-y-5">
      <div className={`grid gap-3 ${report.highlights.length > 3 ? "grid-cols-2 sm:grid-cols-4" : "grid-cols-1 sm:grid-cols-3"}`}>
        {report.highlights.map((h) => (
          <div key={h.label} className="min-w-0 rounded-xl border border-slate-200 bg-white px-3 py-2.5">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{h.label}</p>
            <p className={`mt-0.5 truncate font-semibold tabular-nums text-slate-900 ${dense ? "text-sm" : "text-base"}`} title={h.value}>
              {h.value}
            </p>
          </div>
        ))}
      </div>

      {report.tables.map((t) => {
        const rows = expanded ? t.rows : t.rows.slice(0, maxRows);
        return (
          <section key={t.heading}>
            <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{t.heading}</h4>
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                  <tr>
                    {t.columns.map((c, i) => (
                      <th key={c} className={`whitespace-nowrap px-3 py-2 font-semibold ${t.numeric?.includes(i) ? "text-right" : ""}`}>
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={t.columns.length} className="px-3 py-6 text-center text-sm text-slate-400">
                        No expenses in this period
                      </td>
                    </tr>
                  )}
                  {rows.map((r, ri) => (
                    <tr key={ri}>
                      {r.map((v, i) => (
                        <td
                          key={i}
                          className={`px-3 ${dense ? "py-1.5" : "py-2"} ${
                            t.numeric?.includes(i) ? "whitespace-nowrap text-right tabular-nums" : "max-w-[16rem] truncate"
                          } ${v === "[hidden]" ? "italic text-slate-400" : "text-slate-700"}`}
                          title={v}
                        >
                          {v}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
                {t.footer && (
                  <tfoot className="border-t-2 border-slate-300 font-semibold text-slate-900">
                    <tr>
                      {t.footer.map((v, i) => (
                        <td key={i} className={`px-3 py-2 ${t.numeric?.includes(i) ? "text-right tabular-nums" : ""}`}>
                          {v}
                        </td>
                      ))}
                    </tr>
                  </tfoot>
                )}
              </table>
            </div>
            {t.rows.length > maxRows && (
              <button onClick={() => setExpanded((e) => !e)} className="mt-2 text-xs font-medium text-brand-600 hover:underline">
                {expanded ? "Show fewer rows" : `Show all ${t.rows.length.toLocaleString("en-US")} rows`}
              </button>
            )}
          </section>
        );
      })}

      {report.notes?.map((n) => (
        <p key={n} className="rounded-lg border-l-4 border-amber-400 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {n}
        </p>
      ))}
    </div>
  );
}
