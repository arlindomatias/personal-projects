"use client";

import { useState } from "react";
import type { Expense } from "@/lib/types";
import { monthlyTotals } from "@/lib/analytics";
import { formatCompactCurrency, formatCurrency, formatMonth } from "@/lib/format";
import ChartCard, { DataTable } from "./ChartCard";

const H = 260; // plot height in px

/** Round the axis top up so each of the 4 gridline steps is a "nice" number. */
function niceMax(v: number) {
  if (v <= 0) return 100;
  const raw = v / 4;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((m) => m * pow >= raw)! * pow;
  return step * 4;
}

/** Single-series column chart of monthly totals with hover tooltip. */
export default function MonthlyChart({ expenses, months = 6, className }: { expenses: Expense[]; months?: number; className?: string }) {
  const data = monthlyTotals(expenses, months);
  const max = niceMax(Math.max(...data.map((d) => d.total)));
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * max);
  const [hover, setHover] = useState<number | null>(null);
  const avg = data.reduce((s, d) => s + d.total, 0) / data.length;

  return (
    <ChartCard
      className={className}
      title="Monthly spending"
      subtitle={`Last ${months} months · avg ${formatCurrency(avg)}/month`}
      table={
        <DataTable
          head={["Month", "Expenses", "Total"]}
          rows={data.map((d) => [formatMonth(d.key, "long"), d.count, formatCurrency(d.total)])}
        />
      }
    >
      <div className="flex gap-3">
        {/* Y axis */}
        <div className="relative w-10 shrink-0 text-right text-[11px] tabular-nums text-slate-400" style={{ height: H }} aria-hidden>
          {ticks.map((t) => (
            <span key={t} className="absolute right-0" style={{ bottom: `${(t / max) * 100}%`, transform: "translateY(50%)" }}>
              {formatCompactCurrency(t)}
            </span>
          ))}
        </div>

        <div className="relative flex-1">
          {/* Gridlines */}
          <div className="absolute inset-x-0 top-0" style={{ height: H }} aria-hidden>
            {ticks.map((t) => (
              <div
                key={t}
                className={`absolute inset-x-0 border-t ${t === 0 ? "border-slate-300" : "border-dashed border-slate-100"}`}
                style={{ bottom: `${(t / max) * 100}%` }}
              />
            ))}
          </div>

          {/* Bars */}
          <div className="relative flex items-end gap-1.5 sm:gap-3" style={{ height: H }} role="list" onMouseLeave={() => setHover(null)}>
            {data.map((d, i) => {
              const pct = (d.total / max) * 100;
              const active = hover === i;
              return (
                <div
                  key={d.key}
                  role="listitem"
                  tabIndex={0}
                  aria-label={`${formatMonth(d.key, "long")}: ${formatCurrency(d.total)} across ${d.count} expenses`}
                  className="relative flex h-full flex-1 cursor-default items-end justify-center outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                  onMouseEnter={() => setHover(i)}
                  onFocus={() => setHover(i)}
                  onBlur={() => setHover(null)}
                >
                  {active && <div className="absolute inset-0 rounded-md bg-slate-100/70" aria-hidden />}
                  <div
                    className="relative w-full max-w-[44px] rounded-t transition-[height] duration-500"
                    style={{
                      height: `${pct}%`,
                      minHeight: d.total > 0 ? 4 : 0,
                      backgroundColor: active ? "#1c5cab" : "#2a78d6",
                    }}
                  />
                  {active && (
                    <div
                      className="pointer-events-none absolute z-10 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2.5 py-1.5 text-xs text-white shadow-lg"
                      style={{ bottom: `calc(${Math.min(pct, 80)}% + 8px)`, left: "50%" }}
                    >
                      <div className="font-medium">{formatMonth(d.key, "long")}</div>
                      <div className="tabular-nums text-slate-300">
                        {formatCurrency(d.total)} · {d.count} item{d.count === 1 ? "" : "s"}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* X axis */}
          <div className="mt-2 flex gap-1.5 sm:gap-3" aria-hidden>
            {data.map((d) => (
              <span key={d.key} className="flex-1 text-center text-xs text-slate-500">
                {formatMonth(d.key)}
              </span>
            ))}
          </div>
        </div>
      </div>
    </ChartCard>
  );
}
