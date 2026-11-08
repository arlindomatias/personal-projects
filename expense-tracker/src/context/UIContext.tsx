"use client";

import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import type { Expense } from "@/lib/types";
import ExpenseModal from "@/components/ExpenseModal";
import ConfirmDialog from "@/components/ConfirmDialog";
import { useExpenses } from "./ExpenseContext";
import { formatCurrency } from "@/lib/format";

interface UIApi {
  openAddExpense: () => void;
  openEditExpense: (e: Expense) => void;
  confirmDelete: (e: Expense) => void;
}

const UICtx = createContext<UIApi | null>(null);

export function UIProvider({ children }: { children: ReactNode }) {
  const { deleteExpense } = useExpenses();
  const [modal, setModal] = useState<{ open: boolean; expense: Expense | null }>({ open: false, expense: null });
  const [pendingDelete, setPendingDelete] = useState<Expense | null>(null);

  const openAddExpense = useCallback(() => setModal({ open: true, expense: null }), []);
  const openEditExpense = useCallback((expense: Expense) => setModal({ open: true, expense }), []);
  const confirmDelete = useCallback((e: Expense) => setPendingDelete(e), []);

  return (
    <UICtx.Provider value={{ openAddExpense, openEditExpense, confirmDelete }}>
      {children}
      {modal.open && <ExpenseModal expense={modal.expense} onClose={() => setModal({ open: false, expense: null })} />}
      {pendingDelete && (
        <ConfirmDialog
          title="Delete expense?"
          message={`“${pendingDelete.description}” (${formatCurrency(pendingDelete.amount)}) will be removed. You can undo right after.`}
          confirmLabel="Delete"
          destructive
          onCancel={() => setPendingDelete(null)}
          onConfirm={() => {
            deleteExpense(pendingDelete.id);
            setPendingDelete(null);
          }}
        />
      )}
    </UICtx.Provider>
  );
}

export function useUI() {
  const ctx = useContext(UICtx);
  if (!ctx) throw new Error("useUI must be used inside UIProvider");
  return ctx;
}
