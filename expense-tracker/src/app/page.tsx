"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useExpenses } from "@/context/ExpenseContext";
import { sortExpenses } from "@/lib/analytics";
import { monthKey, todayISO } from "@/lib/format";
import SummaryCards from "@/components/SummaryCards";
import CategoryChart from "@/components/CategoryChart";
import MonthlyChart from "@/components/MonthlyChart";
import ExpenseList from "@/components/ExpenseList";
import ExportDialog from "@/components/export/ExportDialog";
import { EmptyState, LoadError, Skeleton } from "@/components/States";

export default function DashboardPage() {
  const { status, expenses } = useExpenses();
  const [exportOpen, setExportOpen] = useState(false);
  const recent = useMemo(() => sortExpenses(expenses, "date-desc").slice(0, 5), [expenses]);
  const thisMonth = useMemo(() => expenses.filter((e) => monthKey(e.date) === monthKey(todayISO())), [expenses]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">An overview of where your money goes.</p>
        </div>
        {status === "ready" && expenses.length > 0 && (
          <button onClick={() => setExportOpen(true)} className="btn-secondary" aria-haspopup="dialog">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
              <path d="M12 3v12m0 0-4-4m4 4 4-4M4 21h16" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Export data…
          </button>
        )}
      </div>

      {exportOpen && <ExportDialog expenses={expenses} onClose={() => setExportOpen(false)} />}

      {status === "loading" && <DashboardSkeleton />}
      {status === "error" && <LoadError />}
      {status === "ready" && expenses.length === 0 && (
        <EmptyState title="No expenses yet" message="Add an expense to start seeing summaries and charts — or load sample data to explore the app." />
      )}

      {status === "ready" && expenses.length > 0 && (
        <>
          <SummaryCards expenses={expenses} />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
            <MonthlyChart expenses={expenses} className="lg:col-span-3" />
            <CategoryChart
              className="lg:col-span-2"
              expenses={thisMonth.length ? thisMonth : expenses}
              subtitle={thisMonth.length ? "This month" : "All time (nothing recorded this month)"}
            />
          </div>
          <section className="card overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4">
              <h2 className="text-base font-semibold text-slate-900">Recent expenses</h2>
              <Link href="/expenses" className="text-sm font-medium text-brand-600 hover:underline">
                View all →
              </Link>
            </div>
            <div className="border-t border-slate-100">
              <ExpenseList expenses={recent} compact />
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-[120px]" />
        ))}
      </div>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Skeleton className="h-80 lg:col-span-3" />
        <Skeleton className="h-80 lg:col-span-2" />
      </div>
    </div>
  );
}
