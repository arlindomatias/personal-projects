"use client";

import Modal from "./Modal";
import ExpenseForm from "./ExpenseForm";
import type { Expense } from "@/lib/types";
import { useExpenses } from "@/context/ExpenseContext";
import { useToast } from "@/context/ToastContext";
import { formatCurrency } from "@/lib/format";

export default function ExpenseModal({ expense, onClose }: { expense: Expense | null; onClose: () => void }) {
  const { addExpense, updateExpense } = useExpenses();
  const { toast } = useToast();

  return (
    <Modal
      title={expense ? "Edit expense" : "Add expense"}
      description={expense ? "Update the details below." : "Record a new expense. All fields are required."}
      onClose={onClose}
    >
      <ExpenseForm
        initial={expense}
        onCancel={onClose}
        onSubmit={(value) => {
          if (expense) {
            updateExpense(expense.id, value);
            toast("Expense updated");
          } else {
            addExpense(value);
            toast(`Added ${formatCurrency(value.amount)} · ${value.category}`);
          }
          onClose();
        }}
      />
    </Modal>
  );
}
