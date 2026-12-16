"use client";

import type { Expense } from "@/lib/types";
import { CATEGORY_META } from "@/lib/categories";
import { formatCurrency, formatDate } from "@/lib/format";
import { useUI } from "@/context/UIContext";
import CategoryBadge from "./CategoryBadge";

export default function ExpenseList({ expenses, compact = false }: { expenses: Expense[]; compact?: boolean }) {
  const { openEditExpense, confirmDelete } = useUI();

  return (
    <>
      {/* Desktop table */}
      <div className={`hidden overflow-hidden ${compact ? "" : "card"} md:block`}>
        <table className="w-full text-sm">
          <thead className={compact ? "" : "bg-slate-50"}>
            <tr className="border-b border-slate-200 text-left text-xs font-medium uppercase tracking-wide text-slate-500">
              <th className="px-5 py-3 font-medium">Date</th>
              <th className="px-5 py-3 font-medium">Description</th>
              <th className="px-5 py-3 font-medium">Category</th>
              <th className="px-5 py-3 text-right font-medium">Amount</th>
              <th className="w-24 px-5 py-3"><span className="sr-only">Actions</span></th>
            </tr>
          </thead>
          <tbody>
            {expenses.map((e) => (
              <tr key={e.id} className="group border-b border-slate-100 last:border-0 hover:bg-slate-50/70">
                <td className="whitespace-nowrap px-5 py-3 text-slate-500">{formatDate(e.date)}</td>
                <td className="max-w-xs truncate px-5 py-3 font-medium text-slate-900" title={e.description}>
                  {e.description}
                </td>
                <td className="px-5 py-3"><CategoryBadge category={e.category} /></td>
                <td className="whitespace-nowrap px-5 py-3 text-right font-semibold tabular-nums text-slate-900">
                  {formatCurrency(e.amount)}
                </td>
                <td className="px-5 py-3">
                  <Actions onEdit={() => openEditExpense(e)} onDelete={() => confirmDelete(e)} label={e.description} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <ul className={`divide-y divide-slate-100 md:hidden ${compact ? "" : "card"}`}>
        {expenses.map((e) => (
          <li key={e.id} className="flex items-center gap-3 px-4 py-3">
            <span
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-lg"
              style={{ backgroundColor: CATEGORY_META[e.category].soft }}
              aria-hidden
            >
              {CATEGORY_META[e.category].icon}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium text-slate-900">{e.description}</p>
              <p className="text-xs text-slate-500">
                {e.category} · {formatDate(e.date)}
              </p>
            </div>
            <div className="flex flex-col items-end gap-1">
              <span className="font-semibold tabular-nums text-slate-900">{formatCurrency(e.amount)}</span>
              <Actions onEdit={() => openEditExpense(e)} onDelete={() => confirmDelete(e)} label={e.description} />
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

function Actions({ onEdit, onDelete, label }: { onEdit: () => void; onDelete: () => void; label: string }) {
  return (
    <div className="flex justify-end gap-1 transition md:opacity-0 md:focus-within:opacity-100 md:group-hover:opacity-100">
      <button onClick={onEdit} aria-label={`Edit ${label}`} title="Edit" className="icon-btn hover:text-brand-600">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
          <path d="M12 20h9M16.5 3.5a2.1 2.1 0 1 1 3 3L7 19l-4 1 1-4Z" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <button onClick={onDelete} aria-label={`Delete ${label}`} title="Delete" className="icon-btn hover:text-red-600">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
          <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </div>
  );
}
