"use client";

import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { useExpenses } from "@/context/ExpenseContext";
import { filterExpenses, sortExpenses, sum } from "@/lib/analytics";
import { formatCurrency } from "@/lib/format";
import { EMPTY_FILTERS, type ExpenseFilters as Filters, type SortKey } from "@/lib/types";
import ExpenseFilters from "@/components/ExpenseFilters";
import QuickExportButton from "@/components/export/QuickExportButton";
import Link from "next/link";
import ExpenseList from "@/components/ExpenseList";
import ConfirmDialog from "@/components/ConfirmDialog";
import { EmptyState, LoadError, Skeleton } from "@/components/States";

const PAGE = 25;

export default function ExpensesPage() {
  const { status, expenses, clearAll } = useExpenses();
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [sort, setSort] = useState<SortKey>("date-desc");
  const [visible, setVisible] = useState(PAGE);
  const [confirmClear, setConfirmClear] = useState(false);
  const deferredFilters = useDeferredValue(filters);

  const results = useMemo(
    () => sortExpenses(filterExpenses(expenses, deferredFilters), sort),
    [expenses, deferredFilters, sort],
  );
  const total = useMemo(() => sum(results), [results]);

  useEffect(() => setVisible(PAGE), [deferredFilters, sort]);

  const isFiltered = results.length !== expenses.length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Expenses</h1>
          <p className="mt-1 text-sm text-slate-500">Search, filter, edit and export your expenses.</p>
        </div>
        {status === "ready" && expenses.length > 0 && (
          <div className="flex gap-2">
            <button onClick={() => setConfirmClear(true)} className="btn-secondary text-red-600 hover:bg-red-50">
              Clear all
            </button>
            <QuickExportButton expenses={results} sort={sort} label={isFiltered ? "Filtered" : "All time"}>
              Export CSV{isFiltered ? " (filtered)" : ""}
            </QuickExportButton>
            <Link href="/exports" className="btn-secondary">
              More export options
            </Link>
          </div>
        )}
      </div>

      {status === "loading" && (
        <div className="space-y-4" aria-busy="true" aria-label="Loading">
          <Skeleton className="h-40" />
          <Skeleton className="h-96" />
        </div>
      )}
      {status === "error" && <LoadError />}
      {status === "ready" && expenses.length === 0 && (
        <EmptyState title="No expenses recorded" message="Once you add expenses they'll show up here, ready to search and filter." />
      )}

      {status === "ready" && expenses.length > 0 && (
        <>
          <ExpenseFilters filters={filters} onChange={setFilters} sort={sort} onSortChange={setSort} />

          <div className="flex flex-wrap items-baseline justify-between gap-2 px-1 text-sm" aria-live="polite">
            <p className="text-slate-500">
              Showing <span className="font-medium text-slate-900">{Math.min(visible, results.length)}</span> of{" "}
              <span className="font-medium text-slate-900">{results.length}</span>
              {isFiltered && <> (filtered from {expenses.length})</>}
            </p>
            <p className="text-slate-500">
              Total: <span className="font-semibold tabular-nums text-slate-900">{formatCurrency(total)}</span>
            </p>
          </div>

          {results.length === 0 ? (
            <div className="card px-6 py-12 text-center">
              <p className="font-medium text-slate-900">No expenses match these filters</p>
              <button onClick={() => setFilters(EMPTY_FILTERS)} className="mt-3 text-sm font-medium text-brand-600 hover:underline">
                Clear filters
              </button>
            </div>
          ) : (
            <>
              <ExpenseList expenses={results.slice(0, visible)} />
              {visible < results.length && (
                <div className="flex justify-center">
                  <button onClick={() => setVisible((v) => v + PAGE)} className="btn-secondary">
                    Show more ({results.length - visible} remaining)
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}

      {confirmClear && (
        <ConfirmDialog
          title="Delete all expenses?"
          message={`This permanently removes all ${expenses.length} expenses from this browser. Consider exporting a CSV first.`}
          confirmLabel="Delete everything"
          destructive
          onCancel={() => setConfirmClear(false)}
          onConfirm={() => {
            clearAll();
            setConfirmClear(false);
          }}
        />
      )}
    </div>
  );
}
