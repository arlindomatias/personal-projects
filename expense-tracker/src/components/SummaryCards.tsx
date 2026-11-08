"use client";

import type { Expense } from "@/lib/types";
import { dashboardStats } from "@/lib/analytics";
import { CATEGORY_META } from "@/lib/categories";
import { formatCurrency } from "@/lib/format";

export default function SummaryCards({ expenses }: { expenses: Expense[] }) {
  const s = dashboardStats(expenses);
  const change = s.monthChange;

  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      <Card label="Total spending" value={formatCurrency(s.total)} foot={`${s.count} expense${s.count === 1 ? "" : "s"} recorded`} />
      <Card
        label="This month"
        value={formatCurrency(s.monthTotal)}
        foot={
          change === null ? (
            `${s.monthCount} expense${s.monthCount === 1 ? "" : "s"} so far`
          ) : (
            <span className="flex flex-wrap items-center gap-1">
              <span
                className={`inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-xs font-medium ${
                  change > 0 ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"
                }`}
              >
                <span aria-hidden>{change > 0 ? "▲" : "▼"}</span>
                {Math.abs(change * 100).toFixed(0)}%
                <span className="sr-only">{change > 0 ? "more" : "less"}</span>
              </span>
              vs {formatCurrency(s.lastMonthTotal)} last month
            </span>
          )
        }
      />
      <Card label="Daily average" value={formatCurrency(s.dailyAverage)} foot="This month, per calendar day" />
      <Card
        label="Top category"
        value={
          s.topCategory ? (
            <span className="flex items-center gap-2">
              <span aria-hidden className="text-xl">{CATEGORY_META[s.topCategory.category].icon}</span>
              {s.topCategory.category}
            </span>
          ) : (
            "—"
          )
        }
        foot={
          s.topCategory
            ? `${formatCurrency(s.topCategory.total)} · ${(s.topCategory.share * 100).toFixed(0)}% of ${s.topCategoryScope}`
            : "No spending yet"
        }
      />
    </div>
  );
}

function Card({ label, value, foot }: { label: string; value: React.ReactNode; foot: React.ReactNode }) {
  return (
    <div className="card p-4 sm:p-5">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 truncate text-xl font-semibold sm:text-2xl tabular-nums tracking-tight text-slate-900">{value}</p>
      <div className="mt-2 text-xs text-slate-500 sm:text-sm">{foot}</div>
    </div>
  );
}
