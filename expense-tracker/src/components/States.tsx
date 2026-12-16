"use client";

import { useExpenses } from "@/context/ExpenseContext";
import { useUI } from "@/context/UIContext";
import { STORAGE_KEY } from "@/lib/storage";

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-slate-200/70 ${className}`} />;
}

export function EmptyState({ title, message, showActions = true }: { title: string; message: string; showActions?: boolean }) {
  const { openAddExpense } = useUI();
  const { loadSampleData } = useExpenses();
  return (
    <div className="card flex flex-col items-center px-6 py-14 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-2xl" aria-hidden>
        💸
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-slate-500">{message}</p>
      {showActions && (
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <button onClick={openAddExpense} className="btn-primary">
            Add your first expense
          </button>
          <button onClick={loadSampleData} className="btn-secondary">
            Load sample data
          </button>
        </div>
      )}
    </div>
  );
}

export function LoadError() {
  const { error, clearAll } = useExpenses();
  return (
    <div role="alert" className="card border-red-200 bg-red-50 p-6">
      <h3 className="font-semibold text-red-800">We couldn&apos;t read your saved expenses</h3>
      <p className="mt-1 text-sm text-red-700">
        The data in browser storage (<code className="rounded bg-red-100 px-1">{STORAGE_KEY}</code>) appears to be corrupted: {error}
      </p>
      <div className="mt-4 flex gap-2">
        <button onClick={() => window.location.reload()} className="btn-secondary">
          Try again
        </button>
        <button onClick={clearAll} className="btn-danger">
          Reset data
        </button>
      </div>
    </div>
  );
}
