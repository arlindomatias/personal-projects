"use client";

import { useState } from "react";
import type { Expense } from "@/lib/types";
import { totalsByCategory } from "@/lib/analytics";
import { CATEGORY_META } from "@/lib/categories";
import { formatCurrency } from "@/lib/format";
import ChartCard, { DataTable } from "./ChartCard";

/** Horizontal bars: magnitude per category, every bar direct-labelled. */
export default function CategoryChart({ expenses, subtitle, className }: { expenses: Expense[]; subtitle: string; className?: string }) {
  const data = totalsByCategory(expenses).sort((a, b) => b.total - a.total);
  const max = Math.max(...data.map((d) => d.total), 1);
  const [hover, setHover] = useState<string | null>(null);

  return (
    <ChartCard
      className={className}
      title="Spending by category"
      subtitle={subtitle}
      table={
        <DataTable
          head={["Category", "Expenses", "Total", "Share"]}
          rows={data.map((d) => [d.category, d.count, formatCurrency(d.total), `${(d.share * 100).toFixed(1)}%`])}
        />
      }
    >
      <ul className="space-y-3">
        {data.map((d) => {
          const meta = CATEGORY_META[d.category];
          const active = hover === d.category;
          return (
            <li
              key={d.category}
              className="group relative -mx-2 rounded-lg px-2 py-1 transition-colors hover:bg-slate-50"
              onMouseEnter={() => setHover(d.category)}
              onMouseLeave={() => setHover(null)}
              tabIndex={0}
              onFocus={() => setHover(d.category)}
              onBlur={() => setHover(null)}
              aria-label={`${d.category}: ${formatCurrency(d.total)}, ${(d.share * 100).toFixed(1)}% of spending, ${d.count} expenses`}
            >
              <div className="mb-1.5 flex items-baseline justify-between gap-2 text-sm">
                <span className="flex items-center gap-2 text-slate-700">
                  <span aria-hidden>{meta.icon}</span>
                  {d.category}
                </span>
                <span className="tabular-nums text-slate-900">
                  <span className="font-medium">{formatCurrency(d.total)}</span>
                  <span className="ml-2 inline-block w-12 text-right text-xs text-slate-500">{(d.share * 100).toFixed(0)}%</span>
                </span>
              </div>
              <div className="h-2.5 w-full rounded-r bg-slate-100">
                <div
                  className="h-full rounded-r transition-[width] duration-500"
                  style={{ width: `${(d.total / max) * 100}%`, backgroundColor: meta.color, minWidth: d.total > 0 ? 4 : 0 }}
                />
              </div>
              {active && (
                <div className="pointer-events-none absolute right-2 top-full z-10 mt-1 rounded-md bg-slate-900 px-2.5 py-1.5 text-xs text-white shadow-lg">
                  {d.count} expense{d.count === 1 ? "" : "s"} · avg {formatCurrency(d.count ? d.total / d.count : 0)}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </ChartCard>
  );
}
